from collections.abc import Mapping


class ConfigError(Exception):
    pass


def require_database_url(env: Mapping[str, str]) -> str:
    url = env.get('DATABASE_URL')
    if not url:
        raise ConfigError('missing required environment variable: DATABASE_URL')
    return url
