"""
Mini servicio independiente para recibir webhooks de Stripe.

¿Por qué existe esto aparte de app.py?
---------------------------------------
Streamlit no expone rutas HTTP propias (no puede recibir un POST en una URL
tipo /stripe-webhook). Stripe necesita mandar sus eventos a una URL real con
método POST, así que este pequeño servicio FastAPI hace exactamente eso:
recibe el webhook, lo verifica con la firma secreta de Stripe, y actualiza
el plan del usuario directamente en Supabase (la misma base que usa tu app
de Streamlit).

Variables de entorno que necesita (las configuras en Render/Railway, NO en
este archivo):
  - STRIPE_SECRET_KEY       (la misma que usas en Streamlit)
  - STRIPE_WEBHOOK_SECRET   (la que Stripe te da al crear el endpoint del webhook)
  - SUPABASE_URL
  - SUPABASE_KEY
"""

import os
import stripe
from fastapi import FastAPI, Request, HTTPException
from supabase import create_client

app = FastAPI()

stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
STRIPE_WEBHOOK_SECRET = os.environ["STRIPE_WEBHOOK_SECRET"]

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])


@app.get("/")
def home():
    """Solo para confirmar que el servicio está vivo si abres la URL en el navegador."""
    return {"status": "ok", "servicio": "webhook de Stripe para Uniwebmx"}


@app.post("/stripe-webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    # 1. Verificar que el evento de verdad viene de Stripe (firma criptográfica)
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, STRIPE_WEBHOOK_SECRET)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Firma inválida")
    except Exception:
        raise HTTPException(status_code=400, detail="Payload inválido")

    tipo_evento = event["type"]
    data_obj = event["data"]["object"]

    # 2. El pago se completó → activar plan "pro"
    if tipo_evento == "checkout.session.completed":
        username = (data_obj.get("metadata") or {}).get("username")
        if username:
            supabase.table("usuarios").update({"plan": "pro"}).eq("username", username).execute()

    # 3. La suscripción se canceló, expiró o se pausó → regresar a "gratis"
    elif tipo_evento in (
        "customer.subscription.deleted",
        "customer.subscription.paused",
    ):
        username = (data_obj.get("metadata") or {}).get("username")
        if username:
            supabase.table("usuarios").update({"plan": "gratis"}).eq("username", username).execute()

    # 4. Un pago de renovación falló (tarjeta rechazada, etc.) → opcional, lo dejamos
    #    registrado por si luego quieres mandar un correo o degradar el plan tras X intentos.
    elif tipo_evento == "invoice.payment_failed":
        pass

    return {"received": True}
