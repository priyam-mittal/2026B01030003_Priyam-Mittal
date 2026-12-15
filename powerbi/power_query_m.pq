// ============================================================================
// power_query_m.pq
// Power Query M Templates for Power BI Desktop
// Option A: Load reconciled CSV from Python pipeline
// Option B: Load directly from Oracle Star Schema View (VW_POWERBI_SALES_MODEL)
// ============================================================================

// --- OPTION A: CSV Source (Local / GitHub Repo) ---
let
    ProjectRoot = "C:\Users\DEll\.gemini\antigravity\scratch\sales-performance-dashboard",
    Source = Csv.Document(
        File.Contents(ProjectRoot & "\data\processed\clean_retail_sales.csv"),
        [Delimiter=",", Columns=28, Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"order_id", type text},
        {"order_date", type date},
        {"ship_date", type date},
        {"date_key", Int64.Type},
        {"ship_date_key", Int64.Type},
        {"year_num", Int64.Type},
        {"quarter_num", Int64.Type},
        {"month_num", Int64.Type},
        {"month_name", type text},
        {"year_month", type text},
        {"ship_mode", type text},
        {"customer_id", type text},
        {"customer_name", type text},
        {"segment", type text},
        {"region", type text},
        {"state", type text},
        {"city", type text},
        {"postal_code", type text},
        {"product_id", type text},
        {"category", type text},
        {"sub_category", type text},
        {"product_name", type text},
        {"quantity", Int64.Type},
        {"unit_price", type number},
        {"discount_pct", type number},
        {"sales_amount", type number},
        {"cost_amount", type number},
        {"profit_amount", type number}
    })
in
    TypedTable

/*
// --- OPTION B: Oracle Database Star Schema View ---
let
    OracleSource = Oracle.Database("localhost:1521/ORCLPDB1", [HierarchicalNavigation=true]),
    Schema = OracleSource{[Schema="SALES_DW"]}[Data],
    ViewData = Schema{[Name="VW_POWERBI_SALES_MODEL"]}[Data]
in
    ViewData
*/
