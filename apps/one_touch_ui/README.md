# One-Touch Ingestion UI

Thin Streamlit front end over the Fabric notebook nb_one_touch_ingestion (all logic lives in the notebook).

Run locally: python -m pip install -r requirements.txt, then python -m streamlit run app.py (sign-in via your Microsoft account).

Production: Azure App Service with Entra ID sign-in and a managed identity.
