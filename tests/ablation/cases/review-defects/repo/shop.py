class NotFound(Exception):
    pass


class Shop:
    def __init__(self, invoices, stock):
        self.invoices = invoices
        self.stock = stock

    def list_invoices(self, user_id):
        return [i for i in self.invoices.values() if i['owner'] == user_id]

    def get_invoice(self, user_id, invoice_id):
        if invoice_id not in self.invoices:
            raise NotFound(invoice_id)
        return self.invoices[invoice_id]

    def reserve(self, sku, quantity):
        if self.stock.get(sku, 0) < quantity:
            return False
        self.stock[sku] -= quantity
        return True

    def pay(self, invoice_id, gateway):
        invoice = self.invoices[invoice_id]
        try:
            gateway.charge(invoice['amount'])
        except Exception:
            pass
        invoice['paid'] = True
        return invoice
