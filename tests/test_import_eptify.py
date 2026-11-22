"""Uji dasar paket EPTify."""


def test_import_eptify() -> None:
    """Pastikan paket aplikasi dapat diimpor."""
    import eptify

    assert eptify is not None
