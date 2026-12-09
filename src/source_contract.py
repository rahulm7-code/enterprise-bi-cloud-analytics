"""Fixed source table contract, shared by extraction and future staging loads."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class TableSpec:
    columns: tuple[str, ...]
    baseline_rows: int


TABLES = MappingProxyType({
    'customers': TableSpec((
        'customer_id',
        'customer_unique_id',
        'customer_zip_code_prefix',
        'customer_city',
        'customer_state',
    ), 99441),
    'orders': TableSpec((
        'order_id',
        'customer_id',
        'order_status',
        'order_purchase_timestamp',
        'order_approved_at',
        'order_delivered_carrier_date',
        'order_delivered_customer_date',
        'order_estimated_delivery_date',
    ), 99441),
    'order_items': TableSpec((
        'order_id',
        'order_item_id',
        'product_id',
        'seller_id',
        'shipping_limit_date',
        'price',
        'freight_value',
    ), 112650),
    'order_payments': TableSpec((
        'order_id',
        'payment_sequential',
        'payment_type',
        'payment_installments',
        'payment_value',
    ), 103886),
    'order_reviews': TableSpec((
        'review_row_id',
        'review_id',
        'order_id',
        'review_score',
        'review_comment_title',
        'review_comment_message',
        'review_creation_date',
        'review_answer_timestamp',
    ), 99224),
    'products': TableSpec((
        'product_id',
        'product_category_name',
        'product_name_length',
        'product_description_length',
        'product_photos_qty',
        'product_weight_g',
        'product_length_cm',
        'product_height_cm',
        'product_width_cm',
    ), 32951),
    'sellers': TableSpec((
        'seller_id',
        'seller_zip_code_prefix',
        'seller_city',
        'seller_state',
    ), 3095),
    'geolocation_zip': TableSpec((
        'geolocation_zip_code_prefix',
        'representative_latitude',
        'representative_longitude',
        'geolocation_city',
        'geolocation_state',
        'source_row_count',
    ), 19015),
    'product_category_translation': TableSpec((
        'product_category_name',
        'product_category_name_english',
    ), 71),
})
