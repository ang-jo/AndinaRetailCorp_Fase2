"""Genera el proyecto Power BI editable y sus fuentes M y DAX."""

import argparse
import json
from pathlib import Path
import uuid


ROOT = Path(__file__).resolve().parent
PROJECT = 'Andina Retail Corp'
DB = 'DW_AndinaRetailCorp'
SCHEMAS = 'https://developer.microsoft.com/json-schemas/fabric/'
DEFINITION = SCHEMAS + 'item/report/definition/'
USD = '$#,##0.00;($#,##0.00);$0.00'
PCT = '0.0%;(0.0%);0.0%'
INT = '#,##0'
BASE = '#102837'
MUTED = '#4B6672'
TEAL = '#087B77'
LIGHT = '#EDF4F4'


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def definition(kind, version):
    return DEFINITION + f'{kind}/{version}/schema.json'


def m_string(value):
    return '"' + str(value).replace('"', '""') + '"'


def parameter(name, value):
    type_info = 'meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
    return {'name': name, 'kind': 'm', 'expression': f'{m_string(value)} {type_info}'}


def sql_query(name, next_steps=()):
    entries = ['Origen = Sql.Database(ServidorSQL, "' + DB + '")',
               f'Datos = Origen{{[Schema="dbo", Item="{name}"]}}[Data]']
    for step, expression in next_steps:
        entries.append(f'{step} = {expression}')
    return ['let'] + [f'    {entry}{"," if i < len(entries)-1 else ""}'
                      for i, entry in enumerate(entries)] + ['in', '    ' + (next_steps[-1][0] if next_steps else 'Datos')]


def csv_query(filename, types):
    transformations = ', '.join(f'{{"{name}", {kind}}}' for name, kind in types)
    return [
        'let',
        f'    Origen = Csv.Document(File.Contents(CarpetaMineria & "\\{filename}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),',
        f'    Tipos = Table.TransformColumnTypes(Encabezados, {{{transformations}}}, "en-US")',
        'in',
        '    Tipos',
    ]


class Model:
    def __init__(self, server, mining_dir):
        self.tables = {}
        self.relationships = []
        self.parameters = [parameter('ServidorSQL', server), parameter('CarpetaMineria', mining_dir)]

    def table(self, name, schema, query, key=None, hidden=False):
        codes = {'i': 'int64', 's': 'string', 'd': 'dateTime', 'm': 'decimal', 'n': 'double', 'b': 'boolean'}
        columns = []
        for raw in schema.split():
            column_name, code = raw.rstrip('*').split(':')
            column = {'name': column_name, 'dataType': codes[code], 'sourceColumn': column_name,
                      'summarizeBy': 'none', 'isHidden': raw.endswith('*')}
            if column_name == key:
                column['isKey'] = True
            if code == 'd':
                column['formatString'] = 'yyyy-MM-dd'
            if code == 'm':
                column['formatString'] = USD
            columns.append(column)
        self.tables[name] = {'name': name, 'isHidden': hidden, 'columns': columns,
                             'partitions': [{'name': name, 'mode': 'import',
                                             'source': {'type': 'm', 'expression': query}}]}
        return self.tables[name]

    def rel(self, from_table, from_col, to_table, to_col):
        rel_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f'{from_table}.{from_col}>{to_table}.{to_col}'))
        self.relationships.append({'name': rel_id, 'fromTable': from_table, 'fromColumn': from_col,
                                   'toTable': to_table, 'toColumn': to_col,
                                   'fromCardinality': 'many', 'toCardinality': 'one',
                                   'crossFilteringBehavior': 'oneDirection'})

    def measure(self, name, formula, fmt=None, folder='Indicadores'):
        data = {'name': name, 'expression': formula, 'displayFolder': folder}
        if fmt:
            data['formatString'] = fmt
        self.tables['Indicadores'].setdefault('measures', []).append(data)

    def write(self, target):
        model_dir = target / (PROJECT + '.SemanticModel')
        save(model_dir / 'definition.pbism', {'version': '1.0', 'settings': {}})
        save(model_dir / 'model.bim', {
            'compatibilityLevel': 1600,
            'model': {
                'culture': 'es-SV',
                'sourceQueryCulture': 'en-US',
                'dataAccessOptions': {'legacyRedirects': True, 'returnErrorValuesAsNull': False},
                'defaultPowerBIDataSourceVersion': 'powerBI_V3',
                'discourageImplicitMeasures': True,
                'annotations': [{'name': 'PBI_TimeIntelligenceEnabled', 'value': '0'},
                                {'name': 'PBI_QueryOrder', 'value': json.dumps(
                                    [p['name'] for p in self.parameters] + list(self.tables))}],
                'expressions': self.parameters, 'tables': list(self.tables.values()),
                'relationships': self.relationships,
            },
        })
        dax = [f'{m["name"]} = {m["expression"]}' for m in self.tables['Indicadores']['measures']]
        (ROOT / 'medidas_dax.txt').write_text('\n\n'.join(dax) + '\n', encoding='utf-8')
        sources = [f'// {p["name"]}\n{p["expression"]}' for p in self.parameters]
        sources += [f'// {name}\n' + '\n'.join(t['partitions'][0]['source']['expression'])
                    for name, t in self.tables.items()]
        (ROOT / 'powerquery_m.txt').write_text('\n\n'.join(sources) + '\n', encoding='utf-8')


def make_model(server, mining_dir):
    model = Model(server, mining_dir)
    add = model.table
    add('DimMes', 'MesKey:i* MesIndice:i* InicioMes:d MesVisual:s TrimestreVisual:s Anio:i',
        sql_query('DimTiempo', [
            ('Meses', 'Table.SelectRows(Datos, each [Dia] = 1)'),
            ('Clave', 'Table.RenameColumns(Meses, {{"TiempoKey", "MesKey"}, {"Fecha", "InicioMes"}})'),
            ('Indice', 'Table.AddColumn(Clave, "MesIndice", each [Anio]*12+[Mes], Int64.Type)'),
            ('MesVisual', 'Table.AddColumn(Indice, "MesVisual", each Text.Proper(Text.Start([NombreMes], 3)), type text)'),
            ('Trimestre', 'Table.AddColumn(MesVisual, "TrimestreVisual", each "T" & Text.From([Trimestre]), type text)'),
        ]), 'MesKey')
    model.tables['DimMes']['columns'][3]['sortByColumn'] = 'MesIndice'
    add('DimTiempo', 'TiempoKey:i* MesKey:i* Fecha:d Dia:i DiaSemana:s Mes:i NombreMes:s Trimestre:i Semestre:i Anio:i',
        sql_query('DimTiempo', [('ConMes', 'Table.AddColumn(Datos, "MesKey", each [Anio]*10000+[Mes]*100+1, Int64.Type)')]),
        'TiempoKey', hidden=True)
    add('DimCliente', 'ClienteKey:i* ClienteID:s Nombre:s ClienteEtiqueta:s Segmento:s RegionResidenciaKey:i* '
        'FechaRegistro:d AntiguedadAnios:n VigenciaDesde:d VigenciaHasta:d EsActual:b*',
        sql_query('DimCliente', [('ConEtiqueta', 'Table.AddColumn(Datos, "ClienteEtiqueta", each [Nombre] & " · " & [ClienteID], type text)')]),
        'ClienteKey')
    add('DimProducto', 'ProductoKey:i* NombreProducto:s Categoria:s PrecioReferencia:m',
        sql_query('DimProducto'), 'ProductoKey')
    add('DimCanal', 'CanalKey:i* NombreCanal:s', sql_query('DimCanal'), 'CanalKey')
    add('DimVendedor', 'VendedorKey:i* NombreEquipo:s Sede:s', sql_query('DimVendedor'), 'VendedorKey')
    add('DimRegionVenta', 'RegionKey:i* NombreRegion:s', sql_query('DimRegion'), 'RegionKey')
    add('DimRegionResidencia', 'RegionKey:i* NombreRegion:s', sql_query('DimRegion'), 'RegionKey')
    add('FactVentas', 'VentaKey:i* OrdenID:s TiempoKey:i* ClienteKey:i* ProductoKey:i* CanalKey:i* '
        'VendedorKey:i* RegionKey:i* Cantidad:i PrecioUnitario:m Total:m FlagCalidad:b',
        sql_query('FactVentas'), 'VentaKey', hidden=True)
    add('FactFinanzasMensual', 'FinanzasKey:i* TiempoKey:i* Ingresos:m CostoVentas:m GastosOperativos:m '
        'UtilidadNeta:m FlujoCaja:m InversionesRealizadas:m RetornoInversion:n',
        sql_query('FactFinanzasMensual'), 'FinanzasKey', hidden=True)
    add('FactActividadWeb', 'ActividadKey:i* ClienteKey:i* TiempoKey:i* RegionKey:i* VisitasWeb:i ConversionesWeb:i',
        sql_query('FactActividadWeb'), 'ActividadKey', hidden=True)
    add('AsignacionCluster', 'ClienteID:s* Cluster:i* NombreCluster:s*',
        csv_query('asignacion_clientes.csv', [('ClienteID', 'type text'), ('Cluster', 'Int64.Type'),
                                            ('NombreCluster', 'type text')]), 'ClienteID', hidden=True)
    add('PerfilCluster', 'Cluster:i* NombreCluster:s Clientes:i* MontoTotalComprado:n NumeroOrdenes:n '
        'TicketPromedio:n VisitasWeb:n TasaConversionWeb:n Recomendacion:s',
        csv_query('perfil_clusters.csv', [('Cluster', 'Int64.Type'), ('NombreCluster', 'type text'),
            ('Clientes', 'Int64.Type'), ('MontoTotalComprado', 'type number'), ('NumeroOrdenes', 'type number'),
            ('TicketPromedio', 'type number'), ('VisitasWeb', 'type number'), ('TasaConversionWeb', 'type number'),
            ('Recomendacion', 'type text')]), 'Cluster')
    add('Indicadores', 'Aux:s*', ['#table(type table [Aux = text], {{"Andina"}})'])
    add('Metas academicas', 'KPI:s Meta:s Orden:i*', [
        '#table(type table [KPI = text, Meta = text, Orden = Int64.Type], {',
        '    {"Margen bruto", "≥ 42 %", 1},',
        '    {"Margen neto", "≥ 27 %", 2},',
        '    {"ROI", "≥ 110 %", 3},',
        '    {"Flujo de caja", "$37,500 por mes", 4},',
        '    {"Gastos / ingresos", "≤ 15 %", 5},',
        '    {"Crecimiento de ingresos", "≥ 5 % mensual", 6},',
        '    {"Conversión web", "≥ 10 %", 7},',
        '    {"Ventas por cliente", "≥ $6,000", 8},',
        '    {"Ticket promedio", "≥ $850", 9},',
        '    {"Crecimiento de ventas", "≥ 5 % mensual", 10},',
        '    {"Participación por canal", "40 % a 60 %", 11},',
        '    {"Ventas por segmento y categoría", "≥ 5 % mensual", 12}})',
    ])
    model.tables['Metas academicas']['columns'][0]['sortByColumn'] = 'Orden'

    for to_table, key in [('DimTiempo', 'TiempoKey'), ('DimCliente', 'ClienteKey'),
                          ('DimProducto', 'ProductoKey'), ('DimCanal', 'CanalKey'),
                          ('DimVendedor', 'VendedorKey'), ('DimRegionVenta', 'RegionKey')]:
        model.rel('FactVentas', key, to_table, key)
    model.rel('DimTiempo', 'MesKey', 'DimMes', 'MesKey')
    model.rel('FactFinanzasMensual', 'TiempoKey', 'DimMes', 'MesKey')
    model.rel('FactActividadWeb', 'ClienteKey', 'DimCliente', 'ClienteKey')
    model.rel('DimCliente', 'RegionResidenciaKey', 'DimRegionResidencia', 'RegionKey')
    model.rel('DimCliente', 'ClienteID', 'AsignacionCluster', 'ClienteID')
    model.rel('AsignacionCluster', 'Cluster', 'PerfilCluster', 'Cluster')

    add_measures(model)
    return model


def add_measures(model):
    metric = model.measure
    finance = 'Finanzas'
    sales = 'Comercial'
    web = 'Actividad anual'
    for label, col in [('Ingresos contables', 'Ingresos'), ('Costo de ventas', 'CostoVentas'),
                       ('Gastos operativos', 'GastosOperativos'), ('Utilidad neta', 'UtilidadNeta'),
                       ('Flujo de caja', 'FlujoCaja'), ('Inversiones realizadas', 'InversionesRealizadas')]:
        metric(label, f'SUM(FactFinanzasMensual[{col}])', USD, finance)
    metric('Margen bruto', 'DIVIDE([Ingresos contables] - [Costo de ventas], [Ingresos contables])', PCT, finance)
    metric('Margen neto', 'DIVIDE([Utilidad neta], [Ingresos contables])', PCT, finance)
    metric('ROI', 'DIVIDE([Utilidad neta], [Inversiones realizadas])', PCT, finance)
    metric('Índice de gastos operativos', 'DIVIDE([Gastos operativos], [Ingresos contables])', PCT, finance)
    metric('Ventas transaccionales', 'SUM(FactVentas[Total])', USD, sales)
    metric('Órdenes', 'DISTINCTCOUNT(FactVentas[OrdenID])', INT, sales)
    metric('Clientes con compra', 'CALCULATE(DISTINCTCOUNT(DimCliente[ClienteID]), CROSSFILTER(FactVentas[ClienteKey], DimCliente[ClienteKey], BOTH))', INT, sales)
    metric('Clientes registrados', 'DISTINCTCOUNT(DimCliente[ClienteID])', INT, web)
    metric('Ventas por cliente', 'DIVIDE([Ventas transaccionales], [Clientes con compra])', USD, sales)
    metric('Ticket promedio', 'DIVIDE([Ventas transaccionales], [Órdenes])', USD, sales)
    metric('Participación por canal', 'DIVIDE([Ventas transaccionales], CALCULATE([Ventas transaccionales], REMOVEFILTERS(DimCanal)))', PCT, sales)
    metric('Ventas por segmento y categoría', '[Ventas transaccionales]', USD, sales)
    metric('Visitas web anuales', 'SUM(FactActividadWeb[VisitasWeb])', INT, web)
    metric('Conversiones web anuales', 'SUM(FactActividadWeb[ConversionesWeb])', INT, web)
    metric('Conversión web', 'DIVIDE([Conversiones web anuales], [Visitas web anuales])', PCT, web)
    for title, base, folder in [('ingresos', 'Ingresos contables', finance), ('ventas', 'Ventas transaccionales', sales)]:
        metric(f'Crecimiento mensual de {title}',
               f'VAR Mes = SELECTEDVALUE(DimMes[MesIndice])\n'
               f'VAR Anterior = CALCULATE([{base}], FILTER(ALL(DimMes), DimMes[MesIndice] = Mes - 1))\n'
               f'RETURN IF(NOT ISBLANK(Mes) && NOT ISBLANK(Anterior), DIVIDE([{base}] - Anterior, Anterior))',
               PCT, folder)
    metric('Crecimiento trimestral de ventas',
           'VAR Ultimo = MAX(DimMes[MesIndice])\n'
           'VAR Anterior = CALCULATE([Ventas transaccionales], FILTER(ALL(DimMes), DimMes[MesIndice] >= Ultimo - 5 && DimMes[MesIndice] <= Ultimo - 3))\n'
           'RETURN IF(COUNTROWS(VALUES(DimMes[MesIndice])) = 3 && HASONEVALUE(DimMes[TrimestreVisual]) && NOT ISBLANK(Anterior), DIVIDE([Ventas transaccionales] - Anterior, Anterior))',
           PCT, sales)
    metric('Ventas E-commerce',
           'CALCULATE([Participación por canal], DimCanal[NombreCanal] = "E-commerce")', PCT, sales)
    metric('Ventas tienda física',
           'CALCULATE([Participación por canal], DimCanal[NombreCanal] = "Tienda física")', PCT, sales)
    metric('Perfil compra media', 'SELECTEDVALUE(PerfilCluster[MontoTotalComprado])', USD, 'Segmentación')
    metric('Perfil órdenes medias', 'SELECTEDVALUE(PerfilCluster[NumeroOrdenes])', '0.0', 'Segmentación')
    metric('Perfil ticket medio', 'SELECTEDVALUE(PerfilCluster[TicketPromedio])', USD, 'Segmentación')
    metric('Perfil visitas medias', 'SELECTEDVALUE(PerfilCluster[VisitasWeb])', '0.0', 'Segmentación')
    metric('Perfil conversión media', 'SELECTEDVALUE(PerfilCluster[TasaConversionWeb])', PCT, 'Segmentación')

    outcomes = [
        ('Margen bruto', '[Margen bruto]', '0.42', '0.05', False),
        ('Margen neto', '[Margen neto]', '0.27', '0.05', False),
        ('ROI', '[ROI]', '1.10', '0.05', False),
        ('Flujo de caja', '[Flujo de caja]', '37500 * COUNTROWS(VALUES(DimMes[MesKey]))', '[Meta valor] * 0.05', False),
        ('Gastos / ingresos', '[Índice de gastos operativos]', '0.15', '0.05', True),
        ('Crecimiento de ingresos', '[Crecimiento mensual de ingresos]', '0.05', '0.05', False),
        ('Conversión web', '[Conversión web]', '0.10', '0.05', False),
        ('Ventas por cliente', '[Ventas por cliente]', '6000', '300', False),
        ('Ticket promedio', '[Ticket promedio]', '850', '42.5', False),
        ('Crecimiento de ventas', '[Crecimiento mensual de ventas]', '0.05', '0.05', False),
        ('Participación por canal', 'MIN([Ventas E-commerce], [Ventas tienda física])', '0.40', '0.05', False),
        ('Ventas por segmento y categoría', 'IF(HASONEVALUE(DimCliente[Segmento]) && HASONEVALUE(DimProducto[Categoria]), [Crecimiento mensual de ventas])', '0.05', '0.05', False),
    ]
    kpi = "SELECTEDVALUE('Metas academicas'[KPI])"
    for name, index in [('KPI valor', 1), ('Meta valor', 2), ('Tolerancia meta', 3)]:
        metric(name, 'SWITCH(' + kpi + ',\n' + ',\n'.join(f'    "{row[0]}", {row[index]}' for row in outcomes)
               + '\n)', folder='Metas propuestas')
    metric('Resultado KPI',
           'VAR Valor = [KPI valor]\nVAR IndicadorActual = ' + kpi + '\n'
           'RETURN IF(ISBLANK(Valor), "—", SWITCH(TRUE(),\n'
           '  IndicadorActual = "Participación por canal", FORMAT([Ventas E-commerce], "0.0%") & " · " & FORMAT([Ventas tienda física], "0.0%"),\n'
           '  IndicadorActual IN {"Flujo de caja", "Ventas por cliente", "Ticket promedio"}, FORMAT(Valor, "$#,##0.00"),\n'
           '  FORMAT(Valor, "0.0%")))', folder='Metas propuestas')
    metric('Cumplimiento',
           'VAR Valor = [KPI valor]\nVAR Meta = [Meta valor]\nVAR Tol = [Tolerancia meta]\n'
           'VAR Brecha = IF(' + kpi + ' = "Gastos / ingresos", Meta - Valor, Valor - Meta)\n'
           'RETURN IF(ISBLANK(Valor), "Sin evaluación", SWITCH(TRUE(), Brecha >= 0, "Cumple", Brecha > -Tol, "Cerca", "Fuera"))',
           folder='Metas propuestas')
    metric('Color cumplimiento',
           'SWITCH([Cumplimiento], "Cumple", "#057451", "Cerca", "#9A5600", "Fuera", "#9C3847", "#617782")',
           folder='Metas propuestas')


def lit(value):
    if isinstance(value, bool):
        encoded = str(value).lower()
    elif isinstance(value, (int, float)):
        encoded = f'{value}D'
    else:
        encoded = "'" + value.replace("'", "''") + "'"
    return {'expr': {'Literal': {'Value': encoded}}}


def fill(value):
    return {'solid': {'color': lit(value)}}


def properties(**items):
    return [{'properties': {key: lit(value) for key, value in items.items()}}]


def projection(table, name, kind='Column', label=None):
    data = {'field': {kind: {'Expression': {'SourceRef': {'Entity': table}}, 'Property': name}},
            'queryRef': f'{table}.{name}', 'nativeQueryRef': name}
    if label:
        data['displayName'] = label
    return data


def measure(name, label=None):
    return projection('Indicadores', name, 'Measure', label)


class Report:
    def __init__(self, target):
        self.report = target / (PROJECT + '.Report')
        self.pages = []
        self.target = target

    def write(self):
        save(self.target / (PROJECT + '.pbip'), {
            '$schema': SCHEMAS + 'pbip/pbipProperties/1.0.0/schema.json',
            'version': '1.0', 'artifacts': [{'report': {'path': self.report.name}}],
            'settings': {'enableAutoRecovery': True},
        })
        save(self.report / 'definition.pbir', {
            '$schema': SCHEMAS + 'item/report/definitionProperties/2.0.0/schema.json',
            'version': '4.0', 'datasetReference': {'byPath': {'path': '../' + PROJECT + '.SemanticModel'}},
        })
        save(self.report / 'definition/version.json', {'$schema': definition('versionMetadata', '1.0.0'), 'version': '2.0.0'})
        theme = {'name': 'Andina Retail', 'dataColors': [TEAL, '#2262A7', '#E48D45', '#6756AD', '#418C8F', '#BD6271'],
                 'background': '#FFFFFF', 'foreground': BASE, 'tableAccent': TEAL,
                 'good': '#057451', 'neutral': '#9A5600', 'bad': '#9C3847',
                 'textClasses': {'label': {'fontFace': 'Segoe UI', 'color': BASE},
                                 'title': {'fontFace': 'Segoe UI Semibold', 'color': BASE}}}
        save(ROOT / 'tema_andina.json', theme)
        save(self.report / 'StaticResources/RegisteredResources/tema_andina.json', theme)
        theme_version = {'visual': '2.0.0', 'page': '2.0.0', 'report': '3.0.0'}
        save(self.report / 'definition/report.json', {
            '$schema': definition('report', '3.0.0'),
            'themeCollection': {
                'baseTheme': {'name': 'CY24SU02', 'reportVersionAtImport': theme_version, 'type': 'SharedResources'},
                'customTheme': {'name': 'tema_andina.json', 'reportVersionAtImport': theme_version, 'type': 'RegisteredResources'},
            },
            'resourcePackages': [
                {'name': 'SharedResources', 'type': 'SharedResources',
                 'items': [{'name': 'CY24SU02', 'path': 'BaseThemes/CY24SU02.json', 'type': 'BaseTheme'}]},
                {'name': 'RegisteredResources', 'type': 'RegisteredResources',
                 'items': [{'name': 'tema_andina.json', 'path': 'tema_andina.json', 'type': 'CustomTheme'}]},
            ],
        })
        save(self.report / 'definition/pages/pages.json', {
            '$schema': definition('pagesMetadata', '1.0.0'), 'pageOrder': [p.name for p in self.pages],
            'activePageName': self.pages[0].name,
        })
        for page in self.pages:
            page.write()

    def page(self, name, title, subtitle):
        page = Page(self.report, name, title, subtitle)
        self.pages.append(page)
        return page


class Page:
    def __init__(self, report, name, title, subtitle):
        self.name = name
        self.title = title
        self.path = report / 'definition/pages' / name
        self.visuals = []
        self.text('titulo', (22, 12, 1200, 46), title, 32, BASE, 'bold')
        self.text('subtitulo', (22, 57, 1200, 27), subtitle, 14, MUTED)

    def write(self):
        save(self.path / 'page.json', {
            '$schema': definition('page', '2.0.0'), 'displayName': self.title, 'name': self.name,
            'displayOption': 'FitToPage', 'height': 860, 'width': 1440,
            'objects': {'background': [{'properties': {'color': fill(LIGHT), 'transparency': lit(0)}}]},
        })
        for visual in self.visuals:
            save(self.path / 'visuals' / visual['name'] / 'visual.json', visual)

    def visual(self, name, box, visual_type, roles=None, title=None, objects=None, container=None, sort=None):
        x, y, width, height = box
        index = len(self.visuals) * 1000
        visual_id = uuid.uuid5(uuid.NAMESPACE_URL, f'{self.name}/{name}').hex[:20]
        visuals = {'visualType': visual_type}
        containers = {
            'background': [{'properties': {'show': lit(True), 'color': fill('#FFFFFF'), 'transparency': lit(0)}}],
            'padding': properties(top=8, bottom=8, left=12, right=12),
        }
        if title:
            containers['title'] = [{'properties': {'show': lit(True), 'text': lit(title),
                                                  'fontColor': fill(BASE), 'fontSize': lit(13),
                                                  'fontFamily': lit('Segoe UI Semibold')}}]
        if container:
            containers.update(container)
        if roles:
            query = {'queryState': {role: {'projections': fields} for role, fields in roles.items()}}
            if sort:
                binding, order = sort
                query['sortDefinition'] = {'sort': [{'field': binding['field'], 'direction': order}]}
            visuals['query'] = query
        if objects:
            visuals['objects'] = objects
        visuals['visualContainerObjects'] = containers
        self.visuals.append({
            '$schema': definition('visualContainer', '2.0.0'), 'name': visual_id,
            'position': {'x': x, 'y': y, 'width': width, 'height': height, 'z': index, 'tabOrder': index},
            'visual': visuals,
        })

    def text(self, name, box, text, font_size, color, weight='normal'):
        runs = [{'textRuns': [{'value': line, 'textStyle': {'fontSize': f'{font_size}px',
                                                           'fontFamily': 'Segoe UI', 'fontWeight': weight,
                                                           'color': color}}]} for line in text.split('\n')]
        self.visual(name, box, 'textbox', objects={'general': [{'properties': {'paragraphs': runs}}]},
                    container={'background': properties(show=False),
                               'padding': properties(top=0, bottom=0, left=0, right=0)})

    def slicer(self, name, box, field, label, mode='Dropdown'):
        self.visual(name, box, 'slicer', {'Values': [field]},
                    objects={'data': properties(mode=mode), 'header': properties(show=True, text=label)})

    def cards(self, name, box, labels):
        for i, label in enumerate(labels):
            x, y, width, height = box
            card_width = (width - (len(labels)-1)*10) // len(labels)
            self.visual(f'{name}-{i}', (x + i*(card_width+10), y, card_width, height), 'cardVisual',
                        {'Data': [measure(label)]},
                        objects={'value': [{'properties': {'fontSize': lit(24)},
                                            'selector': {'id': 'default'}}],
                                 'label': [{'properties': {'fontSize': lit(10)},
                                            'selector': {'id': 'default'}}]})

    def chart(self, name, box, title, kind, axis, values, tooltip=(), sort=None):
        roles = {'Category': [axis], 'Y': values}
        if tooltip:
            roles['Tooltips'] = list(tooltip)
        settings = {'legend': properties(show=len(values)>1)}
        if kind == 'lineChart':
            settings['categoryAxis'] = properties(axisType='categorical')
        if kind == 'clusteredBarChart':
            settings['labels'] = properties(show=True)
        self.visual(name, box, kind, roles, title, settings,
                    {'visualTooltip': properties(show=True)}, sort)

    def table(self, name, box, title, fields, sort=None, semaforo=False):
        settings = {'grid': properties(textSize=11, rowPadding=5), 'total': properties(totals=False),
                    'columnHeaders': properties(autoSizeColumnWidth=True, columnAdjustment='growToFit')}
        if semaforo:
            status = measure('Cumplimiento')
            color = measure('Color cumplimiento')['field']
            settings['values'] = [{'properties': {'fontColor': {'solid': {'color': {'expr': color}}}},
                                   'selector': {'data': [{'dataViewWildcard': {'matchingOption': 1}}],
                                                'metadata': status['queryRef']}}]
        self.visual(name, box, 'tableEx', {'Values': fields}, title, settings,
                    {'stylePreset': properties(name='AlternatingRows')}, sort)

    def matrix(self, name, box, title, rows, columns, values):
        self.visual(name, box, 'pivotTable', {'Rows': rows, 'Columns': columns, 'Values': values},
                    title, {'grid': properties(textSize=10, rowPadding=5),
                            'columnHeaders': properties(autoSizeColumnWidth=True, columnAdjustment='growToFit')},
                    {'stylePreset': properties(name='AlternatingRows')})

    def navigation(self):
        self.visual('navegacion', (808, 12, 610, 42), 'pageNavigator',
                    container={'background': properties(show=False),
                               'padding': properties(top=0, bottom=0, left=0, right=0)})


def make_report(target):
    report = Report(target)
    month = projection('DimMes', 'MesVisual', label='Mes')
    segment = projection('DimCliente', 'Segmento')
    category = projection('DimProducto', 'Categoria', label='Categoría')
    channel = projection('DimCanal', 'NombreCanal', label='Canal')
    region = projection('DimRegionVenta', 'NombreRegion', label='Región de venta')
    cluster = projection('PerfilCluster', 'NombreCluster', label='Grupo')
    client = projection('DimCliente', 'ClienteEtiqueta', label='Cliente')
    sales = measure('Ventas transaccionales')
    income = measure('Ingresos contables')
    visits = measure('Visitas web anuales')
    orders = measure('Órdenes')
    ticket = measure('Ticket promedio')

    executive = report.page('resumenEjecutivo2024', 'Resumen ejecutivo',
                            'Andina Retail Corp  /  Año fiscal 2024  /  USD')
    executive.slicer('mes', (22, 90, 192, 76), month, 'Mes fiscal')
    executive.text('alcance', (231, 113, 940, 31), 'Ventas de muestra. Diciembre incluye transacciones hasta el día 20.', 14, MUTED)
    executive.cards('cierre', (22, 174, 1396, 112), ['Ingresos contables', 'Utilidad neta', 'Ventas transaccionales',
                    'Margen neto', 'ROI', 'Órdenes', 'Clientes con compra'])
    executive.chart('tendencia', (22, 300, 683, 530), 'Tendencia mensual · USD', 'lineChart', month, [income, sales],
                    [measure('Utilidad neta'), orders], (month, 'Ascending'))
    executive.table('metas', (719, 300, 699, 530), 'Seguimiento de metas académicas',
                    [projection('Metas academicas', 'KPI', label='Indicador'),
                     measure('Resultado KPI', 'Resultado'), projection('Metas academicas', 'Meta'),
                     measure('Cumplimiento')], semaforo=True)

    financial = report.page('analisisFinanciero2024', 'Análisis financiero',
                            'Estado de resultados y liquidez mensual  /  USD')
    financial.slicer('mes', (22, 90, 192, 76), month, 'Mes contable')
    financial.cards('ratios', (22, 174, 1396, 108), ['Margen bruto', 'Margen neto', 'ROI', 'Flujo de caja', 'Índice de gastos operativos'])
    financial.chart('estado', (22, 296, 850, 285), 'Ingresos, costos, gastos y utilidad · USD', 'lineChart', month,
                    [income, measure('Costo de ventas'), measure('Gastos operativos'), measure('Utilidad neta')],
                    [measure('Margen neto')], (month, 'Ascending'))
    financial.chart('crecimiento', (886, 296, 532, 285), 'Crecimiento mensual de ingresos', 'lineChart', month,
                    [measure('Crecimiento mensual de ingresos')], [income], (month, 'Ascending'))
    financial.table('mensual', (22, 594, 1396, 236), 'Detalle financiero por mes',
                    [month, income, measure('Costo de ventas'), measure('Gastos operativos'), measure('Utilidad neta'),
                     measure('Flujo de caja'), measure('Margen bruto'), measure('ROI'), measure('Crecimiento mensual de ingresos')],
                    (month, 'Ascending'))

    commercial = report.page('analisisComercial2024', 'Análisis comercial',
                             'Ventas de muestra  /  Diciembre parcial al día 20  /  USD')
    for i, (field, label) in enumerate([(month, 'Mes fiscal'), (region, 'Región de venta'), (channel, 'Canal'),
                                        (segment, 'Segmento'), (category, 'Categoría')]):
        commercial.slicer(f'filtro-{i}', (22+204*i, 90, 192, 76), field, label)
    commercial.cards('venta', (22, 174, 1396, 96), ['Ventas transaccionales', 'Órdenes', 'Ticket promedio', 'Ventas por cliente'])
    commercial.chart('region', (22, 282, 426, 232), 'Ventas por región', 'clusteredBarChart', region,
                     [sales], [orders, ticket], (sales, 'Descending'))
    commercial.chart('vendedor', (460, 282, 426, 232), 'Ventas por equipo', 'clusteredBarChart',
                     projection('DimVendedor', 'NombreEquipo', label='Equipo'), [sales], [orders], (sales, 'Descending'))
    commercial.chart('canal', (898, 282, 520, 232), 'Participación por canal', 'clusteredBarChart', channel,
                     [measure('Participación por canal')], [sales], (sales, 'Descending'))
    commercial.chart('crecimiento', (22, 526, 426, 304), 'Crecimiento mensual de ventas', 'lineChart', month,
                     [measure('Crecimiento mensual de ventas')], [sales], (month, 'Ascending'))
    commercial.table('producto', (460, 526, 426, 304), 'Productos por ventas',
                     [projection('DimProducto', 'NombreProducto', label='Producto'), category, sales],
                     (sales, 'Descending'))
    commercial.matrix('segmento', (898, 526, 520, 304), 'Ventas por segmento y categoría',
                      [segment], [category], [measure('Ventas por segmento y categoría', 'Ventas')])

    clusters = report.page('clientesSegmenta2024', 'Clientes y segmentación',
                           'Actividad web anual 2024  /  Perfiles K-means del entrenamiento')
    clusters.slicer('segmento', (22, 90, 190, 76), segment, 'Segmento comercial')
    clusters.slicer('cluster', (222, 90, 320, 76), cluster, 'Grupo K-means')
    clusters.text('alcance', (552, 111, 830, 31), 'Los perfiles describen el entrenamiento completo de cada grupo.', 14, MUTED)
    clusters.cards('web', (22, 174, 1396, 98),
                   ['Clientes registrados', 'Visitas web anuales', 'Conversiones web anuales', 'Conversión web'])
    clusters.chart('segmentos', (22, 284, 446, 234), 'Clientes por segmento comercial', 'clusteredBarChart', segment,
                   [measure('Clientes registrados')], [visits, measure('Conversión web')],
                   (measure('Clientes registrados'), 'Descending'))
    clusters.chart('grupos', (480, 284, 450, 234), 'Clientes por grupo K-means', 'clusteredBarChart', cluster,
                   [measure('Clientes registrados')], [sales, measure('Conversión web')],
                   (measure('Clientes registrados'), 'Descending'))
    clusters.table('mayor-valor', (942, 284, 476, 234), 'Clientes de mayor valor',
                   [client, sales, orders], (sales, 'Descending'))
    clusters.table('perfil', (22, 530, 1396, 299), 'Perfil y recomendación comercial por grupo',
                   [cluster, measure('Perfil compra media', 'Compra media'), measure('Perfil órdenes medias', 'Órdenes'),
                    measure('Perfil ticket medio', 'Ticket medio'), measure('Perfil visitas medias', 'Visitas'),
                    measure('Perfil conversión media', 'Conversión'),
                    projection('PerfilCluster', 'Recomendacion', label='Recomendación')])

    for page in report.pages:
        page.navigation()
    report.write()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--servidor', default=r'.\SQLEXPRESS')
    parser.add_argument('--mineria', type=Path, default=ROOT.parent / '06_mineria_datos' / 'resultados')
    args = parser.parse_args()
    make_model(args.servidor, args.mineria.resolve()).write(ROOT)
    make_report(ROOT)


if __name__ == '__main__':
    main()
