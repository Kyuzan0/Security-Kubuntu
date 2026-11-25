from pathlib import Path
root = Path('/home/sfg14/fpc-e340-kubuntu/libfprint/libfprint/drivers/fpc_disum')
def replace(name, old, new):
    path = root / name
    s = path.read_text()
    assert s.count(old)==1, (name, old[:80])
    path.write_text(s.replace(old,new))

replace('fpc_disum_tls.c', '''FpcDisumTls *
fpc_disum_tls_new (const FpcDisumPsk *psk)
{''', '''static unsigned int
psk_client_callback (SSL *ssl, const char *hint, char *identity, unsigned int max_identity_len,
    unsigned char *psk, unsigned int max_psk_len)
{
  FpcDisumTls *self = SSL_get_app_data (ssl);

  (void)hint;
  if (max_identity_len < sizeof psk_identity || max_psk_len < FPC_DISUM_PSK_LEN)
    return 0;

  memcpy (identity, psk_identity, sizeof psk_identity);
  memcpy (psk, self->psk, FPC_DISUM_PSK_LEN);
  return FPC_DISUM_PSK_LEN;
}

static FpcDisumTls *
tls_new (const FpcDisumPsk *psk, gboolean client)
{''')
replace('fpc_disum_tls.c', 'ctx = SSL_CTX_new (TLS_server_method ());', 'ctx = SSL_CTX_new (client ? TLS_client_method () : TLS_server_method ());')
replace('fpc_disum_tls.c', '''  SSL_CTX_set_session_cache_mode (ctx, SSL_SESS_CACHE_SERVER);
  SSL_CTX_set_psk_server_callback (ctx, psk_server_callback);''', '''  if (client)
    {
      SSL_CTX_set_options (ctx, SSL_OP_NO_TICKET);
      SSL_CTX_set_psk_client_callback (ctx, psk_client_callback);
    }
  else
    {
      SSL_CTX_set_session_cache_mode (ctx, SSL_SESS_CACHE_SERVER);
      SSL_CTX_set_psk_server_callback (ctx, psk_server_callback);
    }''')
replace('fpc_disum_tls.c', '  SSL_set_accept_state (self->ssl);', '''  if (client)
    SSL_set_connect_state (self->ssl);
  else
    SSL_set_accept_state (self->ssl);''')
replace('fpc_disum_tls.c', '''void
fpc_disum_tls_free (FpcDisumTls *self)''', '''FpcDisumTls *
fpc_disum_tls_new (const FpcDisumPsk *psk)
{
  return tls_new (psk, FALSE);
}

FpcDisumTls *
fpc_disum_tls_new_client (const FpcDisumPsk *psk)
{
  return tls_new (psk, TRUE);
}

void
fpc_disum_tls_free (FpcDisumTls *self)''')
replace('fpc_disum_tls.h', 'FpcDisumTls *fpc_disum_tls_new (const FpcDisumPsk *psk);', '''FpcDisumTls *fpc_disum_tls_new (const FpcDisumPsk *psk);
/* Acer E340 acts as the TLS server. */
FpcDisumTls *fpc_disum_tls_new_client (const FpcDisumPsk *psk);''')
replace('fpc_disum_session.c', '        self->tls = fpc_disum_tls_new (&self->psk);', '''        self->tls = self->transport->e340 ? fpc_disum_tls_new_client (&self->psk)
                                         : fpc_disum_tls_new (&self->psk);''')
replace('fpc_disum_session.c', '        control_out (self, CMD_TLS_INIT, TLS_INIT_VALUE, NULL, 0);', '''        if (self->transport->e340)
          {
            self->state = ST_HANDSHAKE;
            handshake_pump (self);
          }
        else
          control_out (self, CMD_TLS_INIT, TLS_INIT_VALUE, NULL, 0);''')
