# Laboratorio local de Lumbre

El lanzador extrae estos archivos en dependencias/lab. No se instalan en el Python de Windows.

- [Python para WASI v3.15.3](https://github.com/brettcannon/cpython-wasi-build/releases/tag/v3.15.3). Paquete python-3.15.3-wasi_sdk-33.zip, SHA-256 5c16423350e8ea3fc91d197ba17a3bff79e3ff17e4378c8e47f8f69be277ae09. Contiene python.wasm, lib y LICENSE.
- [Wasmtime 51.0.0](https://pypi.org/project/wasmtime/51.0.0/#files). Paquete wasmtime-51.0.0-py3-none-win_amd64.whl, SHA-256 ee0f1c5da515e1b8caaeb755102421a610704777830771d06290fb1e37a9cc49. La licencia se incluye en wasmtime-51.0.0.dist-info/licenses/LICENSE.

Los hashes corresponden a las descargas originales. Se retiraron los dos archivos comprimidos después de verificar la extracción. Para comprobar el entorno, ejecuta pruebas_motor.py desde el intérprete de la aplicación con el directorio de Lumbre en la ruta de importación.
