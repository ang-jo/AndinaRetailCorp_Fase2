using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.SqlServer.Dts.Pipeline.Wrapper;
using Microsoft.SqlServer.Dts.Runtime;
using DataType = Microsoft.SqlServer.Dts.Runtime.Wrapper.DataType;
using Package = Microsoft.SqlServer.Dts.Runtime.Package;

public static class AndinaPackageBuilder
{
    private sealed class Componente
    {
        public IDTSComponentMetaData100 Metadatos { get; private set; }
        public CManagedComponentWrapper Editor { get; private set; }
        public Componente(MainPipe flujo, string tipo, string nombre)
        {
            Metadatos = flujo.ComponentMetaDataCollection.New();
            Metadatos.ComponentClassID = tipo;
            Editor = Metadatos.Instantiate();
            Editor.ProvideComponentProperties();
            Metadatos.Name = nombre;
        }

        public void Conectar(ConnectionManager conexion, int indice)
        {
            var runtime = Metadatos.RuntimeConnectionCollection[indice];
            runtime.ConnectionManager = DtsConvert.GetExtendedInterface(conexion);
            runtime.ConnectionManagerID = conexion.ID;
        }

        public void CargarMetadatos()
        {
            Editor.AcquireConnections(null);
            try { Editor.ReinitializeMetaData(); }
            finally { Editor.ReleaseConnections(); }
        }
    }

    public static void Save(string excel, string servidor, string proveedorSql, string proveedorExcel,
                            bool compatibilidad, string salida)
    {
        var paquete = new Package {
            Name = compatibilidad ? "Andina_Excel_a_DW_compatible" : "Andina_Excel_a_DW",
            Description = "Excel a staging SSIS, validación y carga a la constelación de Andina Retail Corp.",
            ProtectionLevel = DTSProtectionLevel.DontSaveSensitive,
            MaxConcurrentExecutables = 1
        };
        var sql = paquete.Connections.Add("OLEDB");
        sql.Name = "DW_AndinaRetailCorp";
        sql.ConnectionString = "Provider=" + proveedorSql + ";Data Source=" + servidor
            + ";Initial Catalog=DW_AndinaRetailCorp;Integrated Security=SSPI;TrustServerCertificate=True;";
        sql.Properties["RetainSameConnection"].SetValue(sql, true);
        var libro = paquete.Connections.Add("EXCEL");
        libro.Name = "Libro Andina 2024";
        libro.ConnectionString = "Provider=" + proveedorExcel + ";Data Source=" + excel
            + ";Extended Properties=\"Excel 12.0 Xml;HDR=YES;IMEX=1\";";

        var preparar = Sql(paquete, sql, "01 Preparar staging", "EXEC dbo.usp_PrepararCarga N'SSIS 2022'");
        var clientes = Hoja(paquete, libro, sql, "02 Clientes a staging", "Clientes", "stg_Clientes",compatibilidad);
        var ventas = Hoja(paquete, libro, sql, "03 Ventas a staging", "Ventas", "stg_Ventas",compatibilidad);
        var finanzas = Hoja(paquete, libro, sql, "04 Finanzas a staging", "Finanzas_Mensual", "stg_Finanzas",compatibilidad);
        var cargar = Sql(paquete, sql, "05 Validar y cargar DW", "EXEC dbo.usp_CargarAndina N'SSIS 2022'");
        var control = Sql(paquete, sql, "06 Conciliar y comprobar FK",
            "IF EXISTS (SELECT 1 FROM dbo.etl_Bitacora WHERE CargaID=(SELECT MAX(CargaID) FROM dbo.etl_Bitacora) "
            + "AND (Estado='FALLIDO' OR Extraidos<>Cargados+Rechazados+Excluidos)) "
            + "THROW 51100,N'Falló el control de conciliación de la carga SSIS',1; "
            + "IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE "
            + "(OBJECT_NAME(parent_object_id) LIKE 'Fact%' OR OBJECT_NAME(parent_object_id) LIKE 'Dim%') "
            + "AND (is_disabled=1 OR is_not_trusted=1)) "
            + "THROW 51101,N'Hay una FK inactiva o no verificada',1;");
        Encadenar(paquete, preparar, clientes);
        Encadenar(paquete, clientes, ventas);
        Encadenar(paquete, ventas, finanzas);
        Encadenar(paquete, finanzas, cargar);
        Encadenar(paquete, cargar, control);
        new Application().SaveToXml(salida, paquete, null);
    }

    private static TaskHost Sql(Package paquete, ConnectionManager conexion, string nombre, string sentencia)
    {
        var tarea = (TaskHost)paquete.Executables.Add("STOCK:SQLTask");
        tarea.Name = nombre;
        tarea.DelayValidation = true;
        tarea.Properties["Connection"].SetValue(tarea, conexion.ID);
        tarea.Properties["SqlStatementSource"].SetValue(tarea, sentencia);
        tarea.Properties["BypassPrepare"].SetValue(tarea, true);
        return tarea;
    }

    private static void Encadenar(Package paquete, TaskHost desde, TaskHost hasta)
    {
        paquete.PrecedenceConstraints.Add(desde, hasta).Value = DTSExecResult.Success;
    }

    private static TaskHost Hoja(Package paquete, ConnectionManager libro, ConnectionManager sql,
                                 string nombre, string hoja, string tabla, bool compatibilidad)
    {
        var tarea = (TaskHost)paquete.Executables.Add("STOCK:PipelineTask");
        tarea.Name = nombre;
        tarea.DelayValidation = true;
        var flujo = (MainPipe)tarea.InnerObject;
        var excel = new Componente(flujo, "DTSAdapter.ExcelSource.8", "Excel Source · " + hoja);
        excel.Conectar(libro, 0);
        excel.Editor.SetComponentProperty("AccessMode", 0);
        excel.Editor.SetComponentProperty("OpenRowset", hoja + "$");
        excel.CargarMetadatos();

        var convert = new Componente(flujo, "DTSTransform.DataConvert.8", "Data Conversion · texto Unicode");
        Enlazar(flujo, excel.Metadatos.OutputCollection[0], convert);
        var entrada = convert.Metadatos.InputCollection[0];
        var entradas = entrada.GetVirtualInput();
        var salida = convert.Metadatos.OutputCollection[0];
        var nombres = new Dictionary<string,string>();
        foreach (IDTSVirtualInputColumn100 columna in entradas.VirtualInputColumnCollection)
        {
            string destino = columna.Name;
            string alias = "Origen_" + destino;
            convert.Editor.SetUsageType(entrada.ID, entradas, columna.LineageID, DTSUsageType.UT_READONLY);
            var nueva = convert.Editor.InsertOutputColumnAt(salida.ID, salida.OutputColumnCollection.Count, alias, "");
            convert.Editor.SetOutputColumnDataTypeProperties(salida.ID,nueva.ID,DataType.DT_WSTR,255,0,0,0);
            convert.Editor.SetOutputColumnProperty(salida.ID,nueva.ID,"SourceInputColumnLineageID",columna.LineageID);
            nombres[destino] = alias;
        }
        if (!compatibilidad && (hoja == "Clientes" || hoja == "Ventas"))
        {
            salida = NormalizarCliente(flujo, salida, nombres);
        }
        if (!compatibilidad && hoja == "Ventas")
        {
            var lookup = ResolverCliente(flujo, salida, sql, nombres["ClienteID"]);
            Destino(flujo, lookup.Metadatos.OutputCollection[0], sql, tabla,
                "OLE DB Destination · ventas con cliente", nombres);
            Destino(flujo, lookup.Metadatos.OutputCollection[1], sql, tabla,
                "OLE DB Destination · coincidencia pendiente", nombres);
        }
        else if (!compatibilidad && hoja == "Finanzas_Mensual")
        {
            var split = ClasificarFinanzas(flujo, salida, nombres["Mes"]);
            var separadas = split.Metadatos.OutputCollection.Cast<IDTSOutput100>();
            Destino(flujo,separadas.Single(o => o.Name=="En blanco o nota"),sql,tabla,
                "OLE DB Destination · exclusiones trazables",nombres);
            Destino(flujo,separadas.Single(o => !o.IsErrorOut && o.Name!="En blanco o nota"),sql,tabla,
                "OLE DB Destination · filas contables",nombres);
        }
        else
        {
            Destino(flujo,salida,sql,tabla,"OLE DB Destination · " + tabla,nombres);
        }
        return tarea;
    }

    private static IDTSOutput100 NormalizarCliente(MainPipe flujo, IDTSOutput100 salida,
                                                   Dictionary<string,string> nombres)
    {
        var derivada = new Componente(flujo,"DTSTransform.DerivedColumn.8","Derived Column · ClienteID");
        Enlazar(flujo,salida,derivada);
        var entrada = derivada.Metadatos.InputCollection[0];
        var columnas = entrada.GetVirtualInput();
        var id = columnas.VirtualInputColumnCollection.Cast<IDTSVirtualInputColumn100>()
            .Single(c => c.Name == nombres["ClienteID"]);
        derivada.Editor.SetUsageType(entrada.ID,columnas,id.LineageID,DTSUsageType.UT_READONLY);
        var normalizada = derivada.Metadatos.OutputCollection[0];
        var nueva = derivada.Editor.InsertOutputColumnAt(normalizada.ID,0,"ClienteIDNormalizado","");
        derivada.Editor.SetOutputColumnDataTypeProperties(normalizada.ID,nueva.ID,DataType.DT_WSTR,255,0,0,0);
        derivada.Editor.SetOutputColumnProperty(normalizada.ID,nueva.ID,"FriendlyExpression",
            "UPPER(TRIM(" + id.Name + "))");
        derivada.Editor.SetOutputColumnProperty(normalizada.ID,nueva.ID,"Expression",
            "UPPER(TRIM(#" + id.LineageID + "))");
        nombres["ClienteID"]=nueva.Name;
        return normalizada;
    }

    private static Componente ResolverCliente(MainPipe flujo, IDTSOutput100 salida, ConnectionManager sql, string id)
    {
        var lookup = new Componente(flujo,"DTSTransform.Lookup.8","Lookup · ClienteID en staging");
        lookup.Conectar(sql,0);
        lookup.Editor.SetComponentProperty("SqlCommand",
            "SELECT DISTINCT CONVERT(nvarchar(255),UPPER(TRIM(ClienteID))) AS ClienteID "
            + "FROM dbo.stg_Clientes WHERE ClienteID IS NOT NULL;");
        lookup.Editor.SetComponentProperty("NoMatchBehavior",1);
        lookup.CargarMetadatos();
        Enlazar(flujo,salida,lookup);
        var entrada = lookup.Metadatos.InputCollection[0];
        var columnas = entrada.GetVirtualInput();
        var cliente = columnas.VirtualInputColumnCollection.Cast<IDTSVirtualInputColumn100>().Single(c => c.Name==id);
        var clave = lookup.Editor.SetUsageType(entrada.ID,columnas,cliente.LineageID,DTSUsageType.UT_READONLY);
        lookup.Editor.SetInputColumnProperty(entrada.ID,clave.ID,"JoinToReferenceColumn","ClienteID");
        return lookup;
    }

    private static Componente ClasificarFinanzas(MainPipe flujo, IDTSOutput100 salida, string mes)
    {
        var split = new Componente(flujo,"DTSTransform.ConditionalSplit.8","Conditional Split · mes o descarte");
        Enlazar(flujo,salida,split);
        var entrada = split.Metadatos.InputCollection[0];
        var columnas = entrada.GetVirtualInput();
        var mesOrigen = columnas.VirtualInputColumnCollection.Cast<IDTSVirtualInputColumn100>()
            .Single(c => c.Name==mes);
        split.Editor.SetUsageType(entrada.ID,columnas,mesOrigen.LineageID,DTSUsageType.UT_READONLY);
        var defecto = split.Metadatos.OutputCollection.Cast<IDTSOutput100>().First(o => !o.IsErrorOut);
        var descartes = split.Editor.InsertOutput(DTSInsertPlacement.IP_BEFORE,defecto.ID);
        descartes.Name="En blanco o nota";
        var expr = "ISNULL({0}) ? TRUE : (LEN(TRIM({0})) == 0 || UPPER(LEFT(TRIM({0}),4)) == \"NOTA\")";
        split.Editor.SetOutputProperty(descartes.ID,"FriendlyExpression",String.Format(expr,mesOrigen.Name));
        split.Editor.SetOutputProperty(descartes.ID,"Expression",String.Format(expr,"#" + mesOrigen.LineageID));
        return split;
    }

    private static void Enlazar(MainPipe flujo, IDTSOutput100 salida, Componente destino)
    {
        var camino = flujo.PathCollection.New();
        camino.AttachPathAndPropagateNotifications(salida, destino.Metadatos.InputCollection[0]);
    }

    private static void Destino(MainPipe flujo, IDTSOutput100 salida, ConnectionManager conexion,
                                string tabla, string nombre, Dictionary<string,string> nombres)
    {
        var destino = new Componente(flujo, "DTSAdapter.OLEDBDestination.8", nombre);
        destino.Conectar(conexion, 0);
        destino.Editor.SetComponentProperty("AccessMode", 0);
        destino.Editor.SetComponentProperty("OpenRowset", "[dbo].[" + tabla + "]");
        destino.CargarMetadatos();
        Enlazar(flujo, salida, destino);
        var entrada = destino.Metadatos.InputCollection[0];
        var columnas = entrada.GetVirtualInput();
        foreach (IDTSExternalMetadataColumn100 externa in entrada.ExternalMetadataColumnCollection)
        {
            string alias;
            if (!nombres.TryGetValue(externa.Name,out alias)) continue;
            var columna = columnas.VirtualInputColumnCollection.Cast<IDTSVirtualInputColumn100>()
                .Single(c => c.Name == alias);
            var mapeada = destino.Editor.SetUsageType(entrada.ID,columnas,columna.LineageID,DTSUsageType.UT_READONLY);
            destino.Editor.MapInputColumn(entrada.ID,mapeada.ID,externa.ID);
        }
    }
}
