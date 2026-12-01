// Home > Transform data > New source > Blank query > Advanced editor
let
    Source = Csv.Document(File.Contents("C:\olist_pipeline\outputs\bi\fact_orders.csv"),
                          [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"purchased_at", type datetime}, {"gmv", type number}, {"freight", type number},
        {"payment_value", type number}, {"review_score", Int64.Type},
        {"delivery_days", Int64.Type}, {"is_late", Int64.Type}}, "en-US")
in
    Typed
