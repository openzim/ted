FROM node:26-alpine AS ui

WORKDIR /src/ui
COPY ui/package.json ui/package-lock.json /src/ui/
RUN npm ci

COPY locales /src/locales
COPY ui /src/ui
RUN mkdir -p /src/scraper/src/ted2zim/zimui \
 && npm run build

FROM python:3.14-slim-trixie
LABEL org.opencontainers.image.source=https://github.com/openzim/ted

# Install necessary packages
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      locales-all wget unzip ffmpeg curl libmagic1 \
 && rm -rf /var/lib/apt/lists/* \
 && python -m pip install --no-cache-dir -U \
      pip

# Custom entrypoint
COPY scraper/entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["entrypoint.sh"]

# Install deno (required by yt-dlp)
RUN curl -fsSL https://deno.land/install.sh | sh -s \
  && ln -s /root/.deno/bin/deno /usr/local/bin/deno

# Copy pyproject.toml and its dependencies
COPY README.md /src/
COPY scraper/pyproject.toml scraper/openzim.toml /src/scraper/
COPY scraper/src/ted2zim/__about__.py /src/scraper/src/ted2zim/__about__.py

# Install Python dependencies
RUN pip install --no-cache-dir /src/scraper

# Copy code + associated artifacts
COPY scraper/src /src/scraper/src
COPY scraper/LICENSE /src/scraper/LICENSE

# Copy the UI build into the scraper package before installing it
COPY --from=ui /src/scraper/src/ted2zim/zimui /src/scraper/src/ted2zim/zimui

# Install + remove argparse + cleanup
# argparse is a pif dependency but it is an old version ; we do not need it in recent
# Python versions (it even break ted2zim-multi since allow_abbrev is not supported)
RUN pip install --no-cache-dir /src/scraper \
 && pip uninstall -y argparse \
 && rm -rf /src

RUN mkdir -p /output
WORKDIR /output
CMD ["ted2zim", "--help"]
