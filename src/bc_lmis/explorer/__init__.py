"""Interactive labour-market explorer for the Stage 1 data hub."""

__all__ = ["create_app"]


def create_app():
    from bc_lmis.explorer.app import create_app as _create

    return _create()
