import os


class Config:
    _app_version: str = os.getenv("APP_VERSION", "1.0.0")
    _app_name: str = "CommuteWatch"

    _line_number: dict[str, str] = {
        # RER Lines
        "A": "STIF:Line::C01742:",
        "B": "STIF:Line::C01743:",
        "C": "STIF:Line::C01727:",
        "D": "STIF:Line::C01728:",
        "E": "STIF:Line::C01729:",

        # Transilien Lines
        "H": "STIF:Line::C01737:",
        "J": "STIF:Line::C01739:",
        "K": "STIF:Line::C01738:",
        "L": "STIF:Line::C01740:",
        "N": "STIF:Line::C01736:",
        "P": "STIF:Line::C01730:",
        "R": "STIF:Line::C01731:",
        "U": "STIF:Line::C01741:",

        # Tram Lines

        "T1": "STIF:Line::C01389:",
        "T2": "STIF:Line::C01390:",
        "T3a": "STIF:Line::C01391:",
        "T3b": "STIF:Line::C01679:",
        "T4": "STIF:Line::C01843:",
        "T5": "STIF:Line::C01684:",

        # Metro Lines
        "1": "STIF:Line::C01371:",
        "2": "STIF:Line::C01372:",
        "3": "STIF:Line::C01373:",
        "3bis": "STIF:Line::C01386:",
        "4": "STIF:Line::C01374:",
        "5": "STIF:Line::C01375:",
        "6": "STIF:Line::C01376:",
        "7": "STIF:Line::C01377:",
        "7bis": "STIF:Line::C01387:",
        "8": "STIF:Line::C01378:",
        "9": "STIF:Line::C01379:",
        "10": "STIF:Line::C01380:",
        "11": "STIF:Line::C01381:",
        "12": "STIF:Line::C01382:",
        "13": "STIF:Line::C01383:",
        "14": "STIF:Line::C01384:",
    }

    _line_reference: dict[str, str] = {v: k for k, v in _line_number.items()}

    @property
    def prim_api_key(self) -> str:
        value = os.getenv("PRIM_API_KEY")

        if not value:
            raise ValueError("PRIM_API_KEY is not set")

        return value

    @property
    def database_url(self) -> str:
        password = os.getenv("POSTGRES_PASSWORD")

        if not password:
            raise ValueError("POSTGRES_PASSWORD is not set")

        if not password.isascii() or not password.isalnum():
            raise ValueError("POSTGRES_PASSWORD must contain only letters and digits")

        user = os.getenv("POSTGRES_USER", "commute")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB", "commutewatch")

        return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{db}"

    def _get_version(self):
        return self._app_version

    def _get_name(self):
        return self._app_name

    def get_information(self):
        return {
            "name": self._get_name(),
            "version": self._get_version(),
        }

    def get_line_reference(self, line_number: str) -> str:
        return self._line_number[line_number]