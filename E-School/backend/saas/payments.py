"""FR-17 / FR-18: card entry happens only on the payment provider's hosted page. We keep references, never card data."""
import hashlib
import hmac
import json
import urllib.parse
import urllib.request

from django.conf import settings

from .api import fail


def _cfg():
    return settings.NOVU['PAYMENTS']


def sign_webhook(payload: bytes) -> str:
    return hmac.new(_cfg()['WEBHOOK_SECRET'].encode(), payload, hashlib.sha512).hexdigest()


def verify_webhook_signature(payload: bytes, signature) -> bool:
    return bool(signature) and hmac.compare_digest(sign_webhook(payload), str(signature))


def start_gateway_checkout(payment):
    cfg = _cfg()
    app_url = settings.NOVU['APP_URL']
    if cfg['MODE'] == 'sandbox_local':
        return f'{app_url}/pay/sandbox?payment={payment.id}', f'sbx_{str(payment.id)[:8]}'
    if cfg['MODE'] == 'safepay':
        # Verify these endpoints and fields against Safepay's current merchant API before going live.
        body = json.dumps({'client': cfg['SAFEPAY_API_KEY'], 'amount': payment.amount / 100, 'currency': payment.currency,
                           'environment': cfg['SAFEPAY_ENV']}).encode()
        request = urllib.request.Request(f"{cfg['SAFEPAY_API_BASE']}/order/v1/init", data=body, headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                tracker = json.load(response)['data']['token']
        except Exception:
            fail(502, 'The payment provider could not start checkout. Please try again or choose bank transfer.')
        params = urllib.parse.urlencode({'env': cfg['SAFEPAY_ENV'], 'beacon': tracker, 'order_id': payment.reference, 'source': 'custom',
                                         'redirect_url': f'{app_url}/app/billing?paid={payment.id}', 'cancel_url': f'{app_url}/app/billing'})
        return f"{cfg['SAFEPAY_API_BASE']}/components?{params}", tracker
    fail(500, 'Payment gateway is not configured.')
