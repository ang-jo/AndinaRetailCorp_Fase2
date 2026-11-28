SET NOCOUNT ON;
SELECT name AS Tabla, CASE WHEN name LIKE 'Dim%' THEN N'Dimensión'
                           WHEN name LIKE 'Fact%' THEN N'Hecho'
                           WHEN name LIKE 'stg%' THEN N'Staging'
                           ELSE N'Control' END AS Tipo
FROM sys.tables ORDER BY Tipo, name;

SELECT OBJECT_NAME(parent_object_id) AS Origen, name AS Restriccion,
       OBJECT_NAME(referenced_object_id) AS Referencia
FROM sys.foreign_keys ORDER BY Origen, Restriccion;
