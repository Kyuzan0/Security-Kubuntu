#!/usr/bin/env bash
set -euo pipefail

project=$1
release=$2
work="$project/analisis-rea/edge-158"
test_dir="$work/replay/$release"
mkdir -p "$test_dir"
chown sfg14:sfg14 "$test_dir"
runuser -u sfg14 -- mkdir -p "$test_dir"/{config,cache,data}

sandbox_stage=""
package=""
case "$release" in
    157) ;;
    158|158-policy|158-policy-detail) package="$project/dependensi/edge/paket-158/opt/microsoft/msedge" ;;
    canary-160) package="$project/dependensi/edge/paket-canary-160/opt/microsoft/msedge-canary" ;;
    *) exit 2 ;;
esac
if [[ -n $package ]]; then
    sandbox_stage=$(mktemp -d "$test_dir/.sandbox.XXXXXXXX")
fi

policy_probe=0
browser_test=(--form)
if [[ $release == 158-policy || $release == 158-policy-detail ]]; then
    mount --bind "$work/policy-root" /etc/opt
    mount -o remount,bind,ro /etc/opt
    policy_probe=1
fi
if [[ $release == 158-policy-detail ]]; then
    browser_test=(--policy-only)
fi

xvfb=""
monitor=""
cleanup() {
    if [[ -n $monitor ]]; then kill "$monitor" 2>/dev/null || true; fi
    if [[ -n $xvfb ]]; then kill "$xvfb" 2>/dev/null || true; fi
    if [[ -n $sandbox_stage ]]; then
        umount "$sandbox_stage" 2>/dev/null || true
        rmdir "$sandbox_stage" 2>/dev/null || true
    fi
    chown sfg14:sfg14 "$test_dir"/{xvfb,fprintd}.log 2>/dev/null || true
}
trap cleanup EXIT

if [[ -n $package ]]; then
    # Use the installed AppArmor path. The packaged SUID helper exists only
    # in this namespace's temporary filesystem.
    mount -t tmpfs -o mode=0700,size=1M tmpfs "$sandbox_stage"
    install -o root -g root -m 4755 "$package/msedge-sandbox" "$sandbox_stage/msedge-sandbox"
    mount --bind "$package" /opt/microsoft/msedge
    mount --bind "$sandbox_stage/msedge-sandbox" /opt/microsoft/msedge/msedge-sandbox
    mount -o remount,bind,ro /opt/microsoft/msedge
    [[ $(stat -c '%U:%a' /opt/microsoft/msedge/msedge-sandbox) == root:4755 ]]
    cmp /opt/microsoft/msedge/msedge "$package/msedge"
    cmp /opt/microsoft/msedge/msedge-sandbox "$package/msedge-sandbox"
fi

display_number=88
while [[ -e /tmp/.X11-unix/X$display_number || -e /tmp/.X$display_number-lock ]]; do
    ((display_number += 1))
done
display=":$display_number"
authority="$test_dir/Xauthority"
runuser -u sfg14 -- install -m 0600 /dev/null "$authority"
runuser -u sfg14 -- xauth -q -f "$authority" add "$display" MIT-MAGIC-COOKIE-1 "$(mcookie)"
runuser -u sfg14 -- "$work/display/xvfb/usr/bin/Xvfb" "$display" -screen 0 1280x800x24 \
    -nolisten tcp -auth "$authority" >"$test_dir/xvfb.log" 2>&1 &
xvfb=$!
for attempt in {1..30}; do
    if runuser -u sfg14 -- env DISPLAY="$display" XAUTHORITY="$authority" xdpyinfo >/dev/null 2>&1; then break; fi
    if ! kill -0 "$xvfb" 2>/dev/null; then cat "$test_dir/xvfb.log"; exit 1; fi
    sleep .1
done
runuser -u sfg14 -- env DISPLAY="$display" XAUTHORITY="$authority" xdpyinfo >/dev/null

dbus-monitor --system \
    "type='method_call',interface='net.reactivated.Fprint.Device',member='VerifyStart'" \
    "type='method_call',interface='net.reactivated.Fprint.Device',member='Claim'" \
    "type='method_call',interface='net.reactivated.Fprint.Device',member='ListEnrolledFingers'" \
    >"$test_dir/fprintd.log" &
monitor=$!
sleep .1
runuser -u sfg14 -- fprintd-list sfg14 >/dev/null
runuser -u sfg14 -- env EDGE_HEADED=1 EDGE_POLICY_PROBE="$policy_probe" DISPLAY="$display" XAUTHORITY="$authority" \
    XDG_CONFIG_HOME="$test_dir/config" XDG_CACHE_HOME="$test_dir/cache" XDG_DATA_HOME="$test_dir/data" \
    XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
    PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 "$work/replay/uji_edge.py" "$test_dir" "${browser_test[@]}" 2>&1 \
    | runuser -u sfg14 -- tee "$test_dir/hasil.log"
