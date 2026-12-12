# SQL Server MCP

Servidor **Model Context Protocol (MCP)** en Python para conectar un asistente
de IA con Microsoft SQL Server. Permite comprobar la conexión, explorar
esquemas, describir tablas y ejecutar consultas T-SQL, incluidas consultas en
segundo plano.

Está preparado para **Windows**, autenticación de Windows y clientes MCP con
transporte **stdio**, como Claude Desktop. También admite autenticación SQL.

## 1. ¿Qué es MCP y qué relación tiene con Anthropic?

MCP significa **Model Context Protocol**. Es un estándar abierto para que una
aplicación de IA acceda a herramientas y fuentes de información externas
mediante una interfaz común. Anthropic lo presentó el **25 de noviembre de
2024** para facilitar conexiones con sistemas donde viven los datos y reducir
la necesidad de crear una integración diferente para cada aplicación.
[Anuncio original de Anthropic](https://www.anthropic.com/news/model-context-protocol).

La arquitectura distingue tres participantes:

| Participante | Responsabilidad | Ejemplo en este proyecto |
| --- | --- | --- |
| Host | Aplicación de IA que coordina la interacción con el usuario. | Claude Desktop. |
| Cliente MCP | Componente del host que se comunica con un servidor MCP. | La conexión que abre el host para `sqlserver-local`. |
| Servidor MCP | Programa que expone capacidades externas. | `server.py`, que consulta SQL Server. |

Entre las capacidades del protocolo están las **tools** (funciones ejecutables),
los **resources** (contenido consultable) y los **prompts** (plantillas de
interacción). Este proyecto expone nueve **tools**; no registra resources ni
prompts propios. El transporte stdio comunica al cliente con un proceso local
mediante su entrada y salida estándar.
[Arquitectura oficial de MCP](https://modelcontextprotocol.io/docs/learn/architecture).

### Cómo se aplica a SQL Server

```text
Usuario → aplicación de IA → cliente MCP
                                 ↕ stdio
                            server.py
                                 ↕ pyodbc + controlador ODBC
                            SQL Server
```

Por ejemplo, pides «Muéstrame los productos». La aplicación puede invocar
`list_tables`, `describe_table` y `execute_query`; el servidor valida el SQL,
consulta la base y devuelve los resultados al cliente. El asistente utiliza
esos resultados para responder.

Este servidor no incorpora un modelo de IA ni solicita una clave de la API de
Anthropic. El modelo y su acceso se gestionan en la aplicación cliente.

## 2. Estructura del proyecto

El repositorio mantiene solamente los archivos necesarios para ejecutar y
configurar el servidor, más esta documentación:

```text
sqlserver-mcp/
├── server.py          # Servidor MCP y sus nueve herramientas.
├── manifest.json      # Metadatos y rutas de lanzamiento del equipo del autor.
├── requirements.txt   # Dependencias Python y rangos de versiones.
├── .env.example       # Plantilla de conexión sin credenciales reales.
├── .gitignore         # Exclusiones para datos locales y archivos generados.
└── README.md          # Teoría, instalación, configuración y ejemplos.
```

Durante la instalación tendrás además estos elementos **locales**, excluidos
de Git:

```text
.env                   # Tu servidor, base, autenticación y opciones ODBC.
.venv/                 # Entorno Python, si eliges instalación aislada.
__pycache__/           # Caché que puede generar Python automáticamente.
```

Dentro de `server.py` están la carga de `.env`, creación de conexiones,
validación de consultas, serialización de resultados y gestión de trabajos
en memoria. No necesitas archivos de configuración generados ni scripts
adicionales. El repositorio no incluye una suite de pruebas automatizada.

## 3. Requisitos previos

- Windows y **Python >=3.12,<4.0**, según el manifiesto.
- Git para clonar el repositorio.
- SQL Server disponible, local o remoto, y acceso a una base de datos.
- **Microsoft ODBC Driver 17 o 18 for SQL Server**, compatible con la
  arquitectura de tu instalación de Python.
- Un cliente MCP compatible con servidores locales por stdio.
- SSMS es opcional, pero resulta útil para verificar la conexión y preparar
  los datos de prueba. Instalar SSMS por sí solo no instala el motor SQL Server.

Descarga el controlador desde
[Microsoft: ODBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server).
Las instrucciones siguientes usan **PowerShell**.

## 4. Instalación paso a paso

### Paso 1: descargar el proyecto

```powershell
git clone https://github.com/thonyyap/sqlserver-mcp.git
cd sqlserver-mcp
```

### Paso 2: verificar Python

```powershell
where.exe python3
python3 --version
python3 -c "import sys; print(sys.executable)"
```

Usa un intérprete real, no un alias que abra Microsoft Store. Si tu equipo usa
`python` en lugar de `python3`, sustituye el comando en los pasos siguientes.
Para rutas con espacios, PowerShell necesita `&` delante de la ruta entre
comillas: `& "C:\ruta\Python312\python3.exe" --version`.

### Paso 3: instalar dependencias

**Opción A: con tu Python instalado.** El manifiesto utiliza la ruta absoluta
de `python3.exe` del equipo del autor. En otro equipo, ajusta esa ruta al
intérprete donde instales las dependencias:

```powershell
python3 -m pip install -r requirements.txt
```

**Opción B: con un entorno aislado.** En este caso, configura después el cliente
para usar el `python.exe` de `.venv`:

```powershell
python3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

No es necesario activar el entorno si utilizas su ruta explícita. Mantén el
mismo intérprete para instalar dependencias y ejecutar el servidor.

| Dependencia | Uso |
| --- | --- |
| `mcp` | Implementación del servidor mediante FastMCP. |
| `pyodbc` | Acceso a SQL Server mediante el controlador ODBC instalado. |
| `python-dotenv` | Lectura del archivo `.env`. |
| `sqlglot` | Análisis de T-SQL para validar las consultas. |

### Paso 4: comprobar el controlador ODBC

Con instalación global:

```powershell
python3 -c "import pyodbc; print(pyodbc.drivers())"
```

Con entorno virtual, ejecuta el mismo comando usando
`.\.venv\Scripts\python.exe` en lugar de `python3`. Copia el nombre exacto del
controlador instalado para el siguiente paso.

### Paso 5: crear y configurar `.env`

Solo si todavía no tienes un `.env`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Para una instancia local con autenticación de Windows:

```dotenv
SQLSERVER_SERVER=localhost
SQLSERVER_DATABASE=MCP_SQLServer_Demo
SQLSERVER_DRIVER=ODBC Driver 17 for SQL Server
SQLSERVER_TRUSTED_CONNECTION=yes
SQLSERVER_ENCRYPT=yes
SQLSERVER_TRUST_SERVER_CERTIFICATE=yes
SQLSERVER_TIMEOUT=30
```

`TrustServerCertificate=yes` permite la prueba local con certificado
autofirmado. Para un servidor remoto, usa un certificado confiable y configura
`SQLSERVER_TRUST_SERVER_CERTIFICATE=no`.

| Variable | Qué debes indicar |
| --- | --- |
| `SQLSERVER_SERVER` | `localhost`, una instancia como `localhost\SQLEXPRESS` o `servidor,puerto`. |
| `SQLSERVER_DATABASE` | Nombre de una base existente y accesible. |
| `SQLSERVER_DRIVER` | Nombre exacto devuelto por `pyodbc.drivers()`. Para Driver 18, usa `ODBC Driver 18 for SQL Server`. |
| `SQLSERVER_TRUSTED_CONNECTION` | `yes` para Windows; `no` para usuario y contraseña SQL. |
| `SQLSERVER_ENCRYPT` | `yes` para solicitar cifrado de la conexión. |
| `SQLSERVER_TRUST_SERVER_CERTIFICATE` | Controla si se omite la validación del certificado del servidor. |
| `SQLSERVER_TIMEOUT` | Tiempo límite de ejecución por consulta, en segundos. Por defecto, `30`. |

Con autenticación de Windows se usa la identidad del proceso que inicia el
cliente MCP. No necesitas escribir tu usuario de Windows ni su contraseña.

Si utilizas autenticación SQL, cambia estas variables y completa las dos últimas
en tu `.env` local:

```dotenv
SQLSERVER_TRUSTED_CONNECTION=no
SQLSERVER_USER=tu_usuario_sql
SQLSERVER_PASSWORD=tu_contrasena_sql
```

SQL Server debe permitir ese modo de autenticación y el usuario debe tener
acceso a la base. El código carga `.env` desde la carpeta de `server.py`, aunque
el cliente se ejecute desde otra ubicación. Las variables ya definidas en el
entorno del proceso tienen prioridad sobre `.env`.

## 5. Preparar una base pequeña de prueba

El MCP no crea bases ni tablas al iniciarse. Puedes usar una base existente o
ejecutar lo siguiente desde **SSMS**, conectado a tu instancia y con permisos
para crear la base. Si los datos ya existen, puedes omitir este paso.

```sql
USE master;
GO
IF DB_ID(N'MCP_SQLServer_Demo') IS NULL
    CREATE DATABASE MCP_SQLServer_Demo;
GO
USE MCP_SQLServer_Demo;
GO
IF OBJECT_ID(N'dbo.ProductosDemo', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.ProductosDemo (
        id INT NOT NULL PRIMARY KEY,
        nombre NVARCHAR(100) NOT NULL,
        categoria NVARCHAR(50) NOT NULL,
        precio DECIMAL(10,2) NOT NULL,
        stock INT NOT NULL,
        fecha_registro DATE NOT NULL
    );
END;
GO
INSERT INTO dbo.ProductosDemo
    (id, nombre, categoria, precio, stock, fecha_registro)
SELECT v.* FROM (VALUES
    (1, N'Teclado', N'Accesorios', 85.50, 12, CAST('20261201' AS DATE)),
    (2, N'Mouse', N'Accesorios', 45.00, 20, CAST('20261202' AS DATE)),
    (3, N'Monitor', N'Pantallas', 650.00, 5, CAST('20261203' AS DATE)),
    (4, N'Audifonos', N'Audio', 120.00, 8, CAST('20261204' AS DATE)),
    (5, N'Parlante', N'Audio', 180.00, 4, CAST('20261205' AS DATE))
) AS v(id, nombre, categoria, precio, stock, fecha_registro)
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.ProductosDemo AS p WHERE p.id = v.id
);
GO
SELECT * FROM dbo.ProductosDemo ORDER BY id;
```

El ejemplo no elimina ni reemplaza filas existentes: agrega solamente los IDs
ausentes. Si ya existe una tabla con ese nombre y otra estructura, revísala
antes de ejecutarlo. La preparación se realiza en SSMS, fuera del MCP.

## 6. Verificar la conexión antes de configurar el cliente

Desde la carpeta del proyecto, con instalación global:

```powershell
python3 -c "from server import test_connection; print(test_connection())"
python3 -c "from server import execute_query; print(execute_query('SELECT * FROM dbo.ProductosDemo ORDER BY id'))"
```

Si utilizas `.venv`, reemplaza `python3` por
`.\.venv\Scripts\python.exe`. La primera comprobación debe devolver
`status: OK`, el nombre de la base, usuario, servidor y controlador.
La segunda devuelve los productos. Estas comprobaciones verifican las
funciones y la conexión; la prueba del protocolo MCP se hace desde el cliente.

## 7. Conectar Claude Desktop u otro cliente MCP

Claude Desktop permite editar la configuración desde **Settings → Developer →
Edit Config**. En Windows, el archivo es
`%APPDATA%\Claude\claude_desktop_config.json`. Agrega la entrada dentro de
`mcpServers`, conservando cualquier otro servidor que ya tengas.
[Guía oficial para conectar servidores locales](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

Ejemplo si clonaste el proyecto en `C:\Proyectos\sqlserver-mcp` y utilizas `.venv`:

```json
{
  "mcpServers": {
    "sqlserver-local": {
      "command": "C:\\Proyectos\\sqlserver-mcp\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\Proyectos\\sqlserver-mcp\\server.py"
      ]
    }
  }
}
```

Si instalaste las dependencias en tu Python global, usa la ruta que imprimió
`python3 -c "import sys; print(sys.executable)"` como `command`. Por ejemplo,
una instalación de Python 3.12 puede estar bajo
`C:\Users\TU_USUARIO\AppData\Local\Programs\Python\Python312\python3.exe`.
No copies una ruta de ejemplo sin adaptarla a tu equipo.

Usa rutas absolutas y duplica las barras invertidas dentro de JSON. Cierra y
abre completamente el cliente después de guardar. El cliente iniciará el
proceso; no necesitas dejar otra consola del servidor abierta.

### ¿Para qué sirve `manifest.json`?

El manifiesto declara el nombre, versión, plataforma, punto de entrada y
comando de lanzamiento de la extensión. Está configurado con las rutas
absolutas del equipo del autor:

```json
"mcp_config": {
  "command": "C:\\Users\\USER\\AppData\\Local\\Programs\\Python\\Python312\\python3.exe",
  "args": [
    "C:\\Users\\USER\\Desktop\\Nueva carpeta\\mcp\\Mcp_Base_datos\\MCP_SQLServer\\server.py"
  ]
}
```

Si clonas o mueves el proyecto, cambia `command` por la ruta real de tu Python
y `args[0]` por la ruta real de `server.py`. Si usas un entorno virtual,
`command` debe apuntar al `python.exe` de ese entorno. Conserva las barras
invertidas duplicadas dentro del JSON.

El manifiesto no instala Python, dependencias ni ODBC, y este repositorio no
entrega un paquete `.mcpb` listo para instalar. Para la configuración manual
del cliente utiliza las mismas rutas reales; el cliente debe admitir la
configuración indicada en la sección anterior.
[Especificación oficial del manifiesto](https://github.com/modelcontextprotocol/mcpb/blob/main/MANIFEST.md).

## 8. Herramientas disponibles y ejemplos

| Herramienta | Parámetros | Resultado |
| --- | --- | --- |
| `test_connection` | Ninguno. | Comprueba la conexión y muestra la identidad conectada. |
| `list_schemas` | Ninguno. | Lista los esquemas de la base configurada. |
| `list_tables` | `schema`, por ejemplo `dbo`. | Lista tablas y vistas del esquema. |
| `describe_table` | `schema`, `table`. | Muestra columnas, tipos, posición y nulabilidad. |
| `execute_query` | `sql`. | Ejecuta una consulta y devuelve hasta 500 filas. |
| `start_query` | `sql`. | Inicia un trabajo en segundo plano y devuelve `job_id`. |
| `query_status` | `job_id`. | Consulta el estado del trabajo. |
| `get_query_result` | `job_id`. | Obtiene los resultados del trabajo. |
| `list_query_jobs` | Ninguno. | Lista los trabajos guardados en el proceso actual. |

Puedes pedir al asistente:

1. «Usa sqlserver-local para probar la conexión».
2. «Lista las tablas del esquema dbo y describe ProductosDemo».
3. «Muestra los productos ordenados por precio de mayor a menor».
4. «Calcula el valor del inventario agrupado por categoría».

Consultas de ejemplo para `execute_query`:

```sql
SELECT TOP (5) * FROM dbo.ProductosDemo ORDER BY precio DESC;
```

```sql
SELECT categoria, SUM(precio * stock) AS valor_inventario
FROM dbo.ProductosDemo
GROUP BY categoria;
```

Envía cada consulta por separado. No uses `GO` ni `USE` dentro de
`execute_query`: la base se selecciona mediante `.env`.

Para una ejecución en segundo plano, llama `start_query(sql)`, guarda su
`job_id`, revisa `query_status(job_id)` y, cuando termine, utiliza
`get_query_result(job_id)`. Los estados son `QUEUED`, `RUNNING`, `COMPLETED`
y `ERROR`. No vuelvas a enviar el SQL solo para comprobar si terminó.

## 9. Límites y permisos

- **Lectura:** el validador acepta una sola consulta SELECT/WITH y rechaza
  escritura, sentencias múltiples y SELECT INTO. No sustituye los permisos
  de SQL Server: utiliza una cuenta con acceso de solo lectura para datos reales.
- **Filas:** se recuperan como máximo 500 filas por consulta. El límite no
  reduce necesariamente el trabajo que SQL Server realiza; aplica filtros
  y `TOP` cuando corresponda. No hay paginación implementada.
- **Tiempo:** `SQLSERVER_TIMEOUT` se aplica también a los trabajos en segundo
  plano. El valor inicial es 30 segundos; ajústalo si tu consulta necesita más.
  El tiempo de conexión está fijado en 8 segundos.
- **Trabajos:** viven en memoria y desaparecen al cerrar el proceso. La
  limpieza intenta reducir el historial a 50 antes de crear otro trabajo,
  eliminando solo trabajos terminados; no es un límite estricto de concurrencia.
- **Resultados:** fechas y decimales se convierten a texto para su
  serialización. No hay persistencia, cancelación ni exportación integrada.
- **Privacidad:** el proceso SQL es local, pero los resultados se entregan al
  cliente de IA; su procesamiento depende del proveedor y configuración del
  cliente. No consultes información que no debas compartir con él.
- **Git:** `.env`, `.venv` y cachés están excluidos. Publica `.env.example`
  sin credenciales y conserva tu configuración real solamente en tu equipo.

## 10. Solución de problemas

| Problema | Qué revisar |
| --- | --- |
| `python3` no existe o abre Microsoft Store | Usa el ejecutable real o el comando `python` de tu instalación. |
| `ModuleNotFoundError` | Instala `requirements.txt` con el mismo Python que indica `command` en el cliente. |
| Controlador ODBC no instalado / `IM002` | Ejecuta `pyodbc.drivers()`, instala ODBC y corrige `SQLSERVER_DRIVER`. |
| Error de inicio de sesión | Verifica el modo de autenticación y los permisos del usuario del proceso. |
| No se puede abrir la base | Confirma que existe y que `SQLSERVER_DATABASE` está escrito correctamente. |
| Error de certificado | En local revisa la opción de certificado; en remoto instala o usa un certificado confiable. |
| Tiempo de espera agotado | Revisa servidor, instancia, puerto, acceso de red y duración de la consulta. |
| La herramienta no aparece en el cliente | Valida el JSON, las rutas absolutas y reinicia completamente la aplicación. |
| `job_id` no existe | Confirma que usas el mismo proceso MCP y que el historial no se limpió ni reinició. |

Si ejecutas `python3 server.py` y queda esperando sin mostrar productos, es
normal: espera mensajes MCP por stdin, no consultas escritas en la consola.
Detén esa ejecución manual con `Ctrl+C`. No agregues impresiones de depuración
a stdout del servidor porque ese canal se usa para el protocolo.

## 11. Referencias oficiales

- [Anthropic: presentación de MCP](https://www.anthropic.com/news/model-context-protocol).
- [MCP: arquitectura y conceptos](https://modelcontextprotocol.io/docs/learn/architecture).
- [MCP: conectar servidores locales](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
- [SDK oficial de MCP para Python](https://github.com/modelcontextprotocol/python-sdk).
- [Formato del manifiesto MCP Bundle](https://github.com/modelcontextprotocol/mcpb/blob/main/MANIFEST.md).
- [Microsoft: descarga del controlador ODBC](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server).
