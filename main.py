"""
Demo por consola de las clases del dominio (implementación inicial — práctica 1).

No necesita servidor ni Docker. Recorre los tres casos de uso principales
usando directamente los objetos del diagrama de clases:

    python main.py
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from models import (Administrador, Cliente, Empleado, MetodoPago,  # noqa: E402
                    PasarelaSimulada, Sucursal, Vehiculo,
                    VehiculoNoDisponibleError)


def titulo(texto: str) -> None:
    print(f"\n{'=' * 70}\n  {texto}\n{'=' * 70}")


def main() -> None:
    pasarela = PasarelaSimulada(limite=5000)

    titulo("1. Usuarios (herencia de la clase abstracta Usuario)")
    admin = Administrador(1, "Laura Alonso", "admin@empresa.com", "A-001", password="Admin1234")
    empleado = Empleado(2, "Jacobo Durán", "jacobo@empresa.com", "E-002", password="Empleado123")
    print(admin, "rol:", admin.rol.value)
    print(empleado, "rol:", empleado.rol.value)
    print("¿Contraseña correcta?   ", admin.autenticar("Admin1234"))
    print("¿Contraseña incorrecta? ", admin.autenticar("otra"))
    print("Hash guardado (nunca la contraseña en claro):", admin.password_hash[:35], "...")

    titulo("2. Gestión de la flota (Administrador.gestionar_flota)")
    madrid = Sucursal(1, "Madrid Centro", "Calle Gran Vía 1, Madrid")
    ibiza = Vehiculo(1, "1234BCD", "Seat", "Ibiza", 35.0)
    transit = Vehiculo(2, "5678FGH", "Ford", "Transit", 60.0)
    for v in (ibiza, transit):
        admin.gestionar_flota(madrid, v, "alta")
    print("Disponibles en", madrid.nombre, "->", madrid.listar_disponibles())

    titulo("3. CU «Registrar cliente»")
    cliente = Cliente(1, "Teo Losada", "teo@correo.com", "12345678Z", "600111222",
                      "B-998877", password="Cliente123")
    print(cliente, cliente.to_dict())

    titulo("4. CU «Alquilar vehículo»")
    hoy = date.today()
    alquiler = empleado.registrar_alquiler(cliente, ibiza, hoy, hoy + timedelta(days=3),
                                           MetodoPago.TARJETA, pasarela, id=1)
    print(alquiler)
    print(f"Días: {alquiler.dias}  ·  Coste: {alquiler.coste_total:.2f} €  ·  Pagos: {alquiler.pagos}")
    print("Estado del vehículo:", ibiza.estado.value)

    print("\nIntento de doble reserva del mismo vehículo:")
    try:
        empleado.registrar_alquiler(cliente, ibiza, hoy, hoy + timedelta(days=1),
                                    MetodoPago.EFECTIVO, pasarela)
    except VehiculoNoDisponibleError as e:
        print("  ✔ Rechazado:", e)

    titulo("5. CU «Devolver vehículo» con 2 días de retraso")
    devolucion = hoy + timedelta(days=5)
    empleado.registrar_devolucion(alquiler, ibiza, devolucion, pasarela)
    print(alquiler)
    print(f"Recargo: {alquiler.recargo:.2f} €  (2 días × 35 € × {alquiler.FACTOR_RECARGO})")
    print(f"Coste total: {alquiler.coste_total:.2f} €  ·  Pagado: {alquiler.importe_pagado:.2f} €")
    for p in alquiler.pagos:
        print("   ", p.to_dict())
    print("Estado del vehículo:", ibiza.estado.value)

    titulo("6. Historial del cliente (Cliente.consultar_historial)")
    for a in cliente.consultar_historial():
        print("   ", a)


if __name__ == "__main__":
    main()
