FROM python:3.12-slim
RUN useradd --system --no-create-home app
WORKDIR /srv/casefile
COPY casefile ./casefile
RUN mkdir -p uploads logs && chown app logs
VOLUME ["/srv/casefile/uploads"]
EXPOSE 8200
USER app
CMD ["python", "-m", "casefile"]
