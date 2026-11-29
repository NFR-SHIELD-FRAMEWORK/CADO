FROM python:3.12-slim

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
 && useradd --system --no-create-home loader

ENV ONTOLOGY_DIR=/ontology \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY load_tbox.py load-tbox.conf ./

USER loader
ENTRYPOINT ["python", "/app/load_tbox.py"]
