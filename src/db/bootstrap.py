"""Create missing tables. Only the isolated demo receives fictional records."""
from config import settings
from src.db.engine import engine, session_scope
from src.db.models import Base, Customer, Subscription


def bootstrap():
    Base.metadata.create_all(engine)
    if settings.fictional_data:
        with session_scope() as db:
            if db.get(Customer, 1) is None:
                db.add(Customer(
                    customer_id=1, full_name="Client Démo", phone_number="0600000000",
                    city="Rabat", subscriptions=[
                        Subscription(plan_name="Fibre Démo", monthly_price=200, status="active")
                    ],
                ))


if __name__ == "__main__":
    bootstrap()
    print("SQLite demo ready" if settings.offline_demo else "MySQL tables ready")
