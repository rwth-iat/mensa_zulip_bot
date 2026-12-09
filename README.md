# IAT Mensa Bot

A little Zulip Bot built on the `zulip` package to inform the staff of the [IAT](https://www.iat.rwth-aachen.de/cms/~eety/iat/?lidx=1) (Chair of Information and Automation Systems for Process and Material Technology, RWTH Aachen University) about today's canteen menu, scraped from the website of the Studierendenwerk Aachen.

## License

MIT, see [LICENSE](LICENSE). The bot was originally written by Michael Thies (2020, MIT) and is maintained by the Chair of Information and Automation Systems for Process and Material Technology (IAT), RWTH Aachen University.

## Deployment

The bot runs in Docker and is started with Docker Compose. It posts the menu every workday at 11:25 (Europe/Berlin) and does nothing on days without a menu, such as holidays.

1. Get the code on the server:

   ```
   git clone <repository-url> && cd mensa_zulip_bot
   ```

2. Create the configuration from the sample and fill in the Zulip bot's credentials:

   ```
   cp config.sample.ini config.ini
   ```

   Set `key`, `email` and `site` in `[api]`, and the target `stream` in `[message]`. `config.ini` is not part of the image: it is mounted read-only into the container and is ignored by git, so the key never ends up in the repository or the image.

3. Build and start the container:

   ```
   docker compose up -d --build
   ```

4. Check that it is running. The log should say when the next message is scheduled:

   ```
   docker compose logs -f
   ```

   ```
   INFO:__main__:Scheduling next message for 2026-12-10 11:25:00+01:00.
   ```

The container restarts automatically after a crash or a server reboot (`restart: unless-stopped`).

### Updating

```
git pull
docker compose up -d --build
```

After changing `config.ini`, restart with `docker compose restart`.

### Trying it without waiting for 11:25

To post the menu once, right now, use a test stream (the message pings `@all`). Set `stream=` in `config.ini` accordingly, then:

```
docker compose run --rm mensa-bot python -c "import main, zulip, configparser; c = configparser.ConfigParser(); c.read('config.ini'); main.send_menu(zulip.Client(config_file='config.ini'), c['message']['stream'])"
```

### Development

The menu is scraped from the Studierendenwerk Aachen website in `mensa.py`. If the website changes again, the bot logs an error and posts nothing. Tests run against a saved copy of the page:

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest tests
```
