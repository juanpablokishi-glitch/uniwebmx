# Webhook de Stripe para Uniwebmx — Guía de despliegue

Este servicio es chiquito y solo hace una cosa: recibir los eventos que Stripe
manda cuando algo pasa con un pago o una suscripción, y actualizar el plan del
usuario en Supabase. Corre 24/7, separado de tu app de Streamlit.

## 1. Sube esta carpeta a su propio repo de GitHub

Crea un repositorio nuevo en GitHub (puede llamarse `uniwebmx-webhook`) y sube
SOLO el contenido de esta carpeta (`main.py`, `requirements.txt`, `Procfile`).

```bash
cd webhook_service
git init
git add .
git commit -m "Webhook de Stripe"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/uniwebmx-webhook.git
git push -u origin main
```

## 2. Crea el servicio en Render (gratis)

1. Ve a **render.com** y crea una cuenta (puedes usar tu GitHub para entrar).
2. Dashboard → **New +** → **Web Service**.
3. Conecta el repo `uniwebmx-webhook` que acabas de subir.
4. Configuración:
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free
5. En la sección **Environment Variables**, agrega estas 4 (los valores son los
   mismos que ya tienes en el `secrets.toml` de tu app de Streamlit, excepto
   `STRIPE_WEBHOOK_SECRET` que es nueva — la sacas en el paso 3):
   - `STRIPE_SECRET_KEY`
   - `STRIPE_WEBHOOK_SECRET`  (lo generamos en el siguiente paso)
   - `SUPABASE_URL`
   - `SUPABASE_KEY`
6. Da clic en **Create Web Service**. Tarda 2-3 minutos en desplegar.
7. Cuando termine, Render te da una URL pública, algo como:
   `https://uniwebmx-webhook.onrender.com`

Verifica que esté viva abriendo esa URL en el navegador — debería responder
`{"status":"ok","servicio":"webhook de Stripe para Uniwebmx"}`.

## 3. Conecta el webhook en el Dashboard de Stripe

1. Ve a **dashboard.stripe.com/webhooks** (asegúrate de estar en modo "Test"
   si todavía usas tus keys `sk_test_...`, o en modo "Live" si ya estás en
   producción real — cada modo tiene su propio webhook secret).
2. Da clic en **+ Add endpoint**.
3. **Endpoint URL:** `https://uniwebmx-webhook.onrender.com/stripe-webhook`
4. **Eventos a escuchar** — selecciona estos 3:
   - `checkout.session.completed`
   - `customer.subscription.deleted`
   - `customer.subscription.paused`
5. Guarda. Stripe te va a mostrar un **"Signing secret"** que empieza con
   `whsec_...` — ese es tu `STRIPE_WEBHOOK_SECRET`.
6. Regresa a Render → tu servicio → **Environment** → pega ese valor en la
   variable `STRIPE_WEBHOOK_SECRET` → guarda (Render redeploya solo).

## 4. Probarlo

En el Dashboard de Stripe, dentro del webhook que creaste, hay un botón
**"Send test event"**. Manda un `checkout.session.completed` de prueba y
revisa en Render → **Logs** que llegó la petición sin error 400.

Si quieres una prueba end-to-end real: haz una compra de prueba con una
tarjeta de test de Stripe (`4242 4242 4242 4242`, cualquier fecha futura,
cualquier CVC) desde tu app, y confirma en Supabase que la columna `plan`
del usuario cambió a `"pro"`.

## Notas

- El plan **Free** de Render "duerme" el servicio si no recibe tráfico por un
  rato y tarda ~30 segundos en despertar con la primera petición — para un
  webhook de pagos esto normalmente no es problema porque Stripe reintenta
  automáticamente si el primer intento tarda o falla. Si más adelante quieres
  que esté siempre despierto al instante, el plan pagado de Render (~$7/mes)
  lo resuelve, pero no es necesario para empezar.
- Esto es totalmente independiente del archivo `app.py` de Streamlit — no
  necesitas tocar nada de tu app para que esto funcione, solo coexisten y
  ambos escriben/leen de la misma tabla `usuarios` en Supabase.
