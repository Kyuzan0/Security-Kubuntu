import json
import subprocess
import sys
import tomllib
from pathlib import Path

work = Path(__file__).parent
config = tomllib.loads(Path('/root/.codex/config.toml').read_text())['mcp_servers']['rea']
import os
env = os.environ | config.get('env', {})
proc = subprocess.Popen([config['command'], *config['args']], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
counter = 0

def request(method, params=None, notification=False):
    global counter
    message = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
    if not notification:
        counter += 1
        message['id'] = counter
    print(json.dumps(message), file=proc.stdin, flush=True)
    if notification:
        return
    for line in proc.stdout:
        response = json.loads(line)
        if response.get('id') == counter:
            return response.get('result', response)
    raise RuntimeError(f'MCP connection closed during {method}')

def call(name, **arguments):
    result = request('tools/call', {'name': name, 'arguments': arguments})
    payload = result.get('structuredContent')
    if payload is None:
        payload = result.get('content', result)
        if isinstance(payload, list) and payload and 'text' in payload[0]:
            payload = json.loads(payload[0]['text'])
    out = work / (target.stem.split(chr(92))[-1] + '-' + name + '.json')
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    preview = payload.get('normalized_result', payload) if isinstance(payload, dict) else payload
    print(name, json.dumps(preview, ensure_ascii=False)[:4200], flush=True)
    return payload

target = Path(sys.argv[1])
try:
    request('initialize', {'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'fpc-rea-probe','version':'1'}})
    request('notifications/initialized', notification=True)
    opened = call('open_binary', path=str(target), provider_id='ghidra')
    if 'error' in opened:
        raise RuntimeError('could not open Ghidra target')
    try:
        call('search_strings', mode='regex', pattern=r'(?i)WinUsb|WdfUsb|ControlTransfer|BulkTransfer|USB endpoint|USB pipe|SensorAdapter|FpcSessionService|fpc_enclave|enroll|capture', detail='complete')
        if str(target).endswith('fpc_disum.dll'):
            results = {}
            for name, address in [('CMD_INIT', '0x18002bba0'), ('CMD_ARM', '0x18002bbb0'), ('CMD_GET_IMG', '0x18002bc10')]:
                result = call('xrefs', address=address)
                results[name] = result
            (work / 'driver-command-xrefs.json').write_text(json.dumps(results, indent=2))
        for address in sys.argv[2:]:
            value = call('analyze_function', procedure=address, detail='complete')
            (work / (target.stem.split(chr(92))[-1] + '-' + address + '.json')).write_text(json.dumps(value, indent=2))
        call('export_evidence_bundle', path=str(work / (target.stem.split(chr(92))[-1] + '-variant-evidence.json')), overwrite=True)
    finally:
        call('close_binary')
finally:
    proc.stdin.close()
    try:
        proc.wait(timeout=12)
    except subprocess.TimeoutExpired:
        proc.terminate()
