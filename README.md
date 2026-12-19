# gate-check

Herramienta de consola para estimar la fiabilidad de una cadena, calcular el margen por tarea y revisar una imagen Open Graph. Requiere Python 3.8 o posterior. Los tres comandos usan solo la biblioteca estándar y se ejecutan localmente.

## Ejecución con uvx

```bash
uvx --from git+https://github.com/danielherrodri/gate-check@v1.0.0 gate-check chain --p 0.90
```

## Instalación con pipx

```bash
pipx install git+https://github.com/danielherrodri/gate-check@v1.0.0
gate-check --version
```

Ambas opciones descargan el código con Git. Para consultar la versión también puedes usar `-V`.

## Uso sin conexión

Descarga [gate_check.py](https://github.com/danielherrodri/gate-check/releases/download/v1.0.0/gate_check.py) y [SHA256SUMS.txt](https://github.com/danielherrodri/gate-check/releases/download/v1.0.0/SHA256SUMS.txt) desde el [release v1.0.0](https://github.com/danielherrodri/gate-check/releases/tag/v1.0.0). Copia ambos al mismo directorio y verifica la suma antes de ejecutar el script.

```bash
sha256sum -c SHA256SUMS.txt && python3 gate_check.py -V
```

En macOS puedes verificar con `shasum -a 256 -c SHA256SUMS.txt`. Para usar los ejemplos sin instalar el paquete, sustituye `gate-check` por `python3 gate_check.py`.

## Comandos

### chain

```bash
gate-check chain --p 0.90 --steps 10 --catch 0.90 --retries 2
```

`--p` es la probabilidad de acierto por intento, mayor que 0 y hasta 1. El modelo supone intentos independientes. Solo se reintenta un fallo detectado. Por defecto hay 10 pasos, se detecta el 90 % de los fallos y se permiten 2 reintentos por paso.

En el ejemplo, la probabilidad de completar los diez pasos pasa del 34,87 % al 88,89 %. Cada paso consume en promedio 1,0981 llamadas. Se aprueba a partir del 80 % de fiabilidad con reintentos.

### margin

```bash
gate-check margin --price 100 --tasks 100 --drafts 2.5 --draft-cost 0.12
```

Usa la misma moneda y el mismo periodo para el precio y las tareas. El precio se divide entre las tareas. Al costo de los borradores por tarea se suma `--fixed-cost` (0,04 por defecto). El promedio de borradores puede ser fraccionario.

El ejemplo da un ingreso de 1,00 por tarea, un costo de 0,34 y un margen del 66 %. Para alcanzar `--target` (0,50 por defecto), el promedio máximo es 3,8333 borradores. Con costo por borrador cero, el costo fijo determina si la meta es viable.

### og

```bash
gate-check og portada.png
gate-check og portada.jpg
```

Acepta cabeceras PNG (IHDR) y JPEG (SOF) de 1200 × 630 o 1200 × 627 píxeles. El archivo debe pesar menos de 300 KB (307 200 bytes). Rechaza la extensión SVG y las cabeceras SVG o XML. La inspección de cabecera no decodifica la imagen completa.

## Códigos de salida

| Código | Significado |
| --- | --- |
| 0 | Se cumple el umbral o se muestra la ayuda o versión. |
| 1 | Fiabilidad o margen insuficientes, SVG/XML, exceso de peso o dimensiones no admitidas. |
| 2 | Argumentos inválidos, archivo inaccesible o cabecera no reconocida. El error se escribe en stderr. |

## Plantillas

- [Compuerta 0 y costo de inacción](templates/compuerta-0-coi.md)
- [Contrato de una funcionalidad](templates/spec.md)
- [Conductas críticas](templates/critical_behaviors.md)

## Pruebas

Desde la raíz del repositorio, ejecuta `python3 -B -m unittest discover -s tests -v`.

[Licencia MIT](LICENSE) · Daniel Rodríguez Herrera, 2026.
