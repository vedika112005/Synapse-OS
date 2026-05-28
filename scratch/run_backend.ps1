$env:PYTHONIOENCODING="utf-8"
$env:PYTHONUTF8="1"
cd c:\SynapseOS\apps\api\src
c:\SynapseOS\venv_311\Scripts\python.exe -u -m uvicorn synapse_api.main:app --host 127.0.0.1 --port 8000
