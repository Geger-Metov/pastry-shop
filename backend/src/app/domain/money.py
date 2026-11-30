from decimal import Decimal

# Money is always Decimal (numeric(10, 2) in the database), never float: 0.1 + 0.2 != 0.3.
# The type is just an amount. Currency is stored once per order (Order.currency, ISO 4217) and comes
# from shop settings: item, delivery and payment amounts of an order are in the order currency.
# The UI locale does not affect currency: switching language must not change prices.
type Money = Decimal
