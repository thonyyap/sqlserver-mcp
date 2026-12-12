# SQL Server MCP

Servidor MCP local en Python para consultar Microsoft SQL Server desde un
cliente compatible con **stdio**. Admite autenticacion de Windows o SQL,
exploracion de tablas y consultas en segundo plano.

## Requisitos

- Windows y Python 3.12 o superior, menor que 4.
- Una instancia de SQL Server accesible.
- Microsoft ODBC Driver 17 o 18 for SQL Server. El nombre instalado debe
  coincidir con `SQLSERVER_DRIVER` en `.env`.
- Un cliente MCP compatible con stdio.

## Instalacion

Clona este repositorio, entra en su carpeta y ejecuta en PowerShell:

```powershell
python3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Si el comando disponible en tu equipo es `python`, usalo en lugar de
`python3`. No reemplaces un `.env` existente: conserva su configuracion.

Edita `.env` para indicar tu servidor y base de datos. La plantilla usa
`localhost`, `MCP_SQLServer_Demo` y autenticacion de Windows; no requiere
guardar una contrasena. Si usas autenticacion SQL, cambia
`SQLSERVER_TRUSTED_CONNECTION=no` y completa `SQLSERVER_USER` y
`SQLSERVER_PASSWORD`.

## Datos de demostracion

Con `sqlcmd` instalado, crea la base y cinco productos ficticios:

```powershell
sqlcmd -S localhost -E -C -b -i setup_demo.sql
```

Tambien puedes abrir `setup_demo.sql` en SSMS y ejecutarlo con un usuario
autorizado para crear la base. El script no elimina datos: crea los objetos
si faltan e inserta solamente los IDs ausentes. La preparacion de datos es
externa al servidor MCP.

```sql
USE MCP_SQLServer_Demo;
SELECT * FROM dbo.ProductosDemo ORDER BY id;
```

## Configurar el cliente MCP

Genera los archivos locales con el Python que ejecutara el servidor:

```powershell
.\.venv\Scripts\python.exe configure.py
```

Para usar tu instalacion global en lugar del entorno virtual, instala las
dependencias con `python3 -m pip install -r requirements.txt` y ejecuta
`python3 configure.py`.

El script genera `mcp_config.local.json` con las rutas absolutas del
interprete y del servidor. Agrega la entrada `sqlserver-local` de su objeto
`mcpServers` a la configuracion de tu cliente, conservando las otras
entradas. Reinicia el cliente y pide: «Prueba la conexion de sqlserver-local
y consulta dbo.ProductosDemo».

`manifest.json` es el manifiesto portable para hosts que admiten la
sustitucion `${__dirname}`; el host debe encontrar `python3` con las
dependencias instaladas. No es un instalador ni incluye el controlador ODBC.
`manifest.local.json` conserva una version con las rutas reales para uso
local. Ambos archivos generados quedan excluidos de Git.

Referencia del formato: [MCP Bundle Manifest](https://github.com/modelcontextprotocol/mcpb/blob/main/MANIFEST.md).

## Herramientas

| Herramienta | Funcion |
| --- | --- |
| `test_connection` | Comprueba servidor, base y usuario conectado. |
| `list_schemas` | Lista esquemas. |
| `list_tables` | Lista tablas y vistas de un esquema. |
| `describe_table` | Describe columnas y tipos. |
| `execute_query` | Ejecuta una consulta SELECT/WITH. |
| `start_query` | Inicia una consulta en segundo plano. |
| `query_status` | Consulta el estado usando el job_id. |
| `get_query_result` | Recupera el resultado de un trabajo. |
| `list_query_jobs` | Lista trabajos en memoria. |

## Pruebas y desarrollo

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe smoke_test.py
```

Las pruebas unitarias no requieren SQL Server. `smoke_test.py` inicia un
cliente MCP real, comprueba las nueve herramientas y necesita la base demo
con los cinco productos originales. No modifica los datos. GitHub Actions
ejecuta solamente las pruebas unitarias.

Para iniciar el servidor manualmente ejecuta
`.\.venv\Scripts\python.exe server.py`. Esperara mensajes MCP en stdin;
no es una consola SQL ni un servidor HTTP.

## Seguridad y limites

- No subas `.env`, entornos virtuales ni configuraciones locales. Estan
  excluidos mediante `.gitignore`; publica solamente `.env.example`.
- El validador rechaza escritura, multiples sentencias y SELECT INTO.
  No sustituye los permisos de SQL Server: usa una cuenta de solo lectura
  para tus datos reales. Con Windows se usan los permisos del usuario que
  inicia el cliente.
- `TrustServerCertificate=yes` es para la prueba local con certificado
  autofirmado. En servidores remotos usa un certificado confiable y `no`.
- Se devuelven hasta 500 filas por consulta. Los trabajos viven en memoria
  y desaparecen al cerrar el proceso; se limpian resultados antiguos sin
  eliminar trabajos activos. No hay cancelacion ni paginacion.
- `SQLSERVER_TIMEOUT` limita la duracion de las consultas; por defecto
  son 30 segundos, tambien para trabajos en segundo plano.
