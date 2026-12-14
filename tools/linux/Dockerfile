# Disposable test environment only. The app itself needs no Docker or pip packages.
FROM debian:bookworm-slim AS brave
RUN apt-get update -qq && apt-get install -y --no-install-recommends ca-certificates curl python3 python3-websocket sudo >/dev/null
RUN curl -fsSLo /usr/share/keyrings/brave-browser-archive-keyring.gpg https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg && \
    curl -fsSLo /etc/apt/sources.list.d/brave-browser-release.sources https://brave-browser-apt-release.s3.brave.com/brave-browser.sources && \
    apt-get update && apt-get install -y --no-install-recommends brave-browser && brave-browser --version
RUN useradd -m tester && echo 'tester ALL=(root) NOPASSWD: /usr/bin/python3 -I /work/bfo.py *' > /etc/sudoers.d/tester
WORKDIR /work
COPY demo.py verify.py ./
USER tester
ENV TERM=xterm-256color
CMD ["python3", "demo.py"]

FROM brave AS gui-test
USER root
RUN apt-get update -qq && apt-get install -y --no-install-recommends python3-tk xvfb fonts-dejavu-core && \
    install -d -m 1777 /tmp/.X11-unix
COPY check_gui.py check_session.py ./
USER tester
ENV DISPLAY=:83
CMD ["sh", "-ec", "Xvfb :83 -nolisten tcp -screen 0 1280x900x24 & sleep 1; exec python3 -u check_gui.py"]

FROM brave AS preview
