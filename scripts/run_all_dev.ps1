Start-Process powershell -ArgumentList "-NoExit", "-Command", "python scheduler.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python -m streamlit run app.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python -m uvicorn api:app --host 0.0.0.0 --port 8000"
