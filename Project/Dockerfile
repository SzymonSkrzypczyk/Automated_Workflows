FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /app
ADD --checksum=sha256:cae5ded666d8573dd33060bc66fbac21eea8b101a6b56e2af8bd590fcfa65d79 https://snapshot.debian.org/file/8970d5d8442de89fdf973b9c214299790b6726bb /tmp/libexpat1.deb
RUN dpkg -i /tmp/libexpat1.deb && rm /tmp/libexpat1.deb
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PROJ_NETWORK=OFF DATA_ROOT=/data
COPY Project/requirements.lock .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.lock && pip check
COPY Labs/eo-processing/eo_processing/ eo_processing/
COPY Project/ .
ENTRYPOINT ["python","-m","pipeline.cli"]
CMD ["web"]
