from datetime import date

import httpx

from ..config import Settings


class NovaPoshta:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def call(self, model: str, method: str, properties: dict) -> dict:
        if not self.settings.nova_poshta_api_key:
            raise RuntimeError("NOVA_POSHTA_API_KEY не настроен")
        payload = {"apiKey": self.settings.nova_poshta_api_key, "modelName": model, "calledMethod": method, "methodProperties": properties}
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(self.settings.nova_poshta_api_url, json=payload)
            response.raise_for_status()
            result = response.json()
        if not result.get("success"):
            raise RuntimeError("Nova Poshta: " + "; ".join(result.get("errors") or ["неизвестная ошибка"]))
        return result

    async def create_recipient(self, first_name: str, last_name: str, phone: str) -> dict:
        result = await self.call("ContactPerson", "save", {"FirstName": first_name, "LastName": last_name, "Phone": phone, "CounterpartyType": "PrivatePerson", "CounterpartyProperty": "Recipient"})
        row = (result.get("data") or [{}])[0]
        return {"ref": row.get("Ref"), "contact_ref": (row.get("ContactPersonData") or [{}])[0].get("Ref")}

    async def create_shipment(self, order) -> str:
        recipient = await self.create_recipient(order.first_name, order.last_name, order.phone)
        props = {
            "PayerType": "Recipient", "PaymentMethod": "Cash", "DateTime": date.today().strftime("%d.%m.%Y"),
            "CargoType": "Parcel", "Weight": "1", "ServiceType": "WarehouseWarehouse", "SeatsAmount": "1",
            "Description": "Снеки и напитки LIT ENERGY", "Cost": str(max(1, order.total_minor // 100)),
            "CitySender": self.settings.np_sender_city_ref, "Sender": self.settings.np_sender_ref,
            "SenderAddress": self.settings.np_sender_address_ref, "ContactSender": self.settings.np_sender_contact_ref,
            "SendersPhone": self.settings.np_sender_phone, "CityRecipient": order.city_ref,
            "Recipient": recipient["ref"], "RecipientAddress": order.warehouse_ref,
            "ContactRecipient": recipient["contact_ref"], "RecipientsPhone": order.phone,
        }
        result = await self.call("InternetDocument", "save", props)
        return (result.get("data") or [{}])[0].get("IntDocNumber") or ""

    async def track(self, ttn: str, phone: str | None = None) -> dict:
        document = {"DocumentNumber": ttn}
        if phone:
            document["Phone"] = phone
        result = await self.call("TrackingDocument", "getStatusDocuments", {"Documents": [document]})
        return (result.get("data") or [{}])[0]
