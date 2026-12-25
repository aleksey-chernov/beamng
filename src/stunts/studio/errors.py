class StuntError(Exception):
    """Something the person at the keyboard can act on; the command line prints it and exits with 1."""


class LostRun(StuntError):
    """The game dropped the stunt half way. Nothing is wrong with it, so it can be tried again."""


class GameNotAnswering(StuntError):
    def __init__(self):
        super().__init__(
            "BeamNG is not answering. It is closed, busy loading, or was started without its MCP server."
        )
