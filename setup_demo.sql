USE [master];
GO
IF DB_ID(N'MCP_SQLServer_Demo') IS NULL
    CREATE DATABASE [MCP_SQLServer_Demo];
GO
USE [MCP_SQLServer_Demo];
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
INSERT INTO dbo.ProductosDemo (id, nombre, categoria, precio, stock, fecha_registro)
SELECT v.* FROM (VALUES
    (1, N'Teclado', N'Accesorios', 85.50, 12, CAST('20261201' AS DATE)),
    (2, N'Mouse', N'Accesorios', 45.00, 20, CAST('20261202' AS DATE)),
    (3, N'Monitor', N'Pantallas', 650.00, 5, CAST('20261203' AS DATE)),
    (4, N'Audifonos', N'Audio', 120.00, 8, CAST('20261204' AS DATE)),
    (5, N'Parlante', N'Audio', 180.00, 4, CAST('20261205' AS DATE))
) AS v(id, nombre, categoria, precio, stock, fecha_registro)
WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductosDemo AS p WHERE p.id = v.id);
GO
SELECT * FROM dbo.ProductosDemo ORDER BY id;
