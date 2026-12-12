import pytest

from envio_whatsapp.telefonos import normalizar


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("3000000001", "573000000001"),
        ("300 000 0001", "573000000001"),
        ("+57 300-000-0001", "573000000001"),
        ("(57) 3000000001", "573000000001"),
        ("0057 300 000 0001", "573000000001"),
        ("573000000001", "573000000001"),
        ("+1 (415) 555-0100", "14155550100"),
        ("+52 55 1234 5678", "525512345678"),
    ],
)
def test_formatos_aceptados(texto, esperado):
    assert normalizar(texto) == (esperado, "")


@pytest.mark.parametrize(
    "texto, motivo",
    [
        ("", "Sin teléfono."),
        ("12345", "Número local de 5 dígitos; se esperaban 10."),
        ("6012345678", "No es un celular colombiano (debe empezar por 3)."),
        ("+123", "Longitud inválida para un número internacional (3 dígitos)."),
    ],
)
def test_formatos_rechazados(texto, motivo):
    assert normalizar(texto) == (None, motivo)


def test_otro_pais_por_defecto():
    assert normalizar("5512345678", indicativo="52") == ("525512345678", "")
