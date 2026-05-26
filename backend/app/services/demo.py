"""Demo seed / reset for the landing page.

Every entity written here carries a stable `DEMO-` code or license-plate
prefix. `reset_demo()` uses those prefixes as the only delete predicates —
so even if the flag is flipped on against a populated instance, this
cannot touch real data.

The set is intentionally small but exercises every feature shipped:
  • warehouse + zones + bins (PR #1)
  • SKUs + lots + initial inventory (PR #1 + #4 putaway side-effects)
  • ASN + receipt (PR #1)
  • Orders in mixed states (PR #1)
  • PickList with optimized route (PR #3)
  • Putaway tasks (PR #4)
  • Cycle count (PR #5)
  • Worker + shift (PR #6)
  • SlottingMove suggestion (PR #7)
  • DockDoor + Trailer + YardAppointment (PR #8)
  • Carton types (PR #12)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.inventory import CycleCount, InventoryLevel
from app.models.labor import Shift, Worker
from app.models.order import Order, OrderLine
from app.models.packaging import CartonType
from app.models.picking import PickList, PickListLine
from app.models.receiving import ASN, ASNLine, PutawayTask, Receipt, ReceiptLine
from app.models.returns import Return, ReturnLine
from app.models.sku import SKU, Lot
from app.models.slotting import SlottingMove
from app.models.user import User
from app.models.warehouse import Bin, Warehouse, Zone
from app.models.yard import DockDoor, Trailer, YardAppointment
from app.services.auth import hash_password

DEMO_PREFIX = "DEMO-"
DEMO_WAREHOUSE_CODE = "DEMO-WH"


@dataclass
class DemoCredentials:
    email: str
    password: str
    name: str
    role: str


@dataclass
class DemoStatus:
    enabled: bool
    seeded: bool
    warehouse_id: str | None
    counts: dict[str, int]
    credentials: DemoCredentials | None = None


async def gather_status(db: AsyncSession, *, enabled: bool) -> DemoStatus:
    wh = (
        await db.execute(select(Warehouse).where(Warehouse.code == DEMO_WAREHOUSE_CODE))
    ).scalar_one_or_none()
    if wh is None:
        return DemoStatus(enabled=enabled, seeded=False, warehouse_id=None, counts={})
    counts = {
        "skus": len(
            (await db.execute(select(SKU.id).where(SKU.code.like(f"{DEMO_PREFIX}%")))).all()
        ),
        "orders": len(
            (await db.execute(select(Order.id).where(Order.warehouse_id == wh.id))).all()
        ),
        "workers": len(
            (await db.execute(select(Worker.id).where(Worker.code.like(f"{DEMO_PREFIX}%")))).all()
        ),
        "picklists": len(
            (await db.execute(select(PickList.id).where(PickList.warehouse_id == wh.id))).all()
        ),
        "returns": len(
            (await db.execute(select(Return.id).where(Return.warehouse_id == wh.id))).all()
        ),
    }
    return DemoStatus(enabled=enabled, seeded=True, warehouse_id=str(wh.id), counts=counts)


async def seed_demo(db: AsyncSession) -> DemoStatus:
    """Idempotent: if a DEMO warehouse already exists, wipe + reseed."""
    await reset_demo(db)
    now = datetime.now(timezone.utc)

    # ── Demo user (so the landing can auto-log-in) ──────────────────────
    db.add(
        User(
            email=settings.demo_user_email.lower(),
            password_hash=hash_password(settings.demo_user_password),
            name=settings.demo_user_name,
            role=settings.demo_user_role,
        )
    )

    # ── Warehouse + zones + bins ────────────────────────────────────────
    wh = Warehouse(
        code=DEMO_WAREHOUSE_CODE,
        name="DClaw Demo Warehouse",
        address="100 Demo Way, Springfield",
    )
    db.add(wh)
    await db.flush()

    storage = Zone(warehouse_id=wh.id, code="DEMO-STORE", name="Storage", kind="storage")
    receiving = Zone(warehouse_id=wh.id, code="DEMO-RCV", name="Receiving", kind="receiving")
    staging = Zone(warehouse_id=wh.id, code="DEMO-STAGE", name="Staging", kind="staging")
    db.add_all([storage, receiving, staging])
    await db.flush()

    bins: list[Bin] = []
    bin_specs = [
        # (code, aisle, rack, shelf, capacity)
        ("DEMO-A1-R1-S1", "1", "1", "1", 200),
        ("DEMO-A1-R2-S1", "1", "2", "1", 200),
        ("DEMO-A2-R1-S1", "2", "1", "1", 200),
        ("DEMO-A5-R1-S1", "5", "1", "1", 300),
        ("DEMO-A10-R1-S1", "10", "1", "1", 500),
    ]
    for code, aisle, rack, shelf, cap in bin_specs:
        bins.append(
            Bin(
                zone_id=storage.id,
                code=code,
                aisle=aisle,
                rack=rack,
                shelf=shelf,
                capacity_units=cap,
            )
        )
    rcv_bin = Bin(zone_id=receiving.id, code="DEMO-RCV-1", capacity_units=1000)
    stage_bin = Bin(zone_id=staging.id, code="DEMO-STAGE-1", capacity_units=1000)
    db.add_all(bins + [rcv_bin, stage_bin])
    await db.flush()

    # ── SKUs (with dims so packaging works) ─────────────────────────────
    skus = [
        SKU(code="DEMO-SKU-WIDGET", name="Widget", unit_of_measure="EA",
            length_cm=10, width_cm=8, height_cm=5, weight_g=200, velocity_class="A"),
        SKU(code="DEMO-SKU-GADGET", name="Gadget", unit_of_measure="EA",
            length_cm=15, width_cm=12, height_cm=7, weight_g=450, velocity_class="A"),
        SKU(code="DEMO-SKU-BOLT", name="Bolt M8", unit_of_measure="EA",
            length_cm=4, width_cm=2, height_cm=2, weight_g=15, velocity_class="C"),
        SKU(code="DEMO-SKU-CRATE", name="Crate", unit_of_measure="EA",
            length_cm=40, width_cm=30, height_cm=25, weight_g=3000, velocity_class="B"),
    ]
    db.add_all(skus)
    await db.flush()

    lot = Lot(sku_id=skus[1].id, lot_code="DEMO-LOT-001",
              expires_at=now + timedelta(days=180))
    db.add(lot)
    await db.flush()

    # ── Initial on-hand ─────────────────────────────────────────────────
    inv = [
        InventoryLevel(sku_id=skus[0].id, bin_id=bins[0].id, quantity=80),
        InventoryLevel(sku_id=skus[1].id, bin_id=bins[1].id, lot_id=lot.id, quantity=40),
        InventoryLevel(sku_id=skus[2].id, bin_id=bins[3].id, quantity=4),  # low-stock alert
        InventoryLevel(sku_id=skus[3].id, bin_id=bins[4].id, quantity=12),
    ]
    db.add_all(inv)

    # ── Inbound flow: ASN + receipt ─────────────────────────────────────
    asn = ASN(reference="DEMO-ASN-001", supplier_name="Acme Supply",
              warehouse_id=wh.id, expected_at=now + timedelta(hours=4))
    asn.lines.append(ASNLine(sku_id=skus[0].id, expected_quantity=50))
    asn.lines.append(ASNLine(sku_id=skus[3].id, expected_quantity=10))
    db.add(asn)
    await db.flush()

    receipt = Receipt(reference="DEMO-RCV-001", asn_id=asn.id, warehouse_id=wh.id,
                      status="in_progress")
    receipt.lines.append(ReceiptLine(sku_id=skus[0].id, quantity=50))
    receipt.lines.append(ReceiptLine(sku_id=skus[3].id, quantity=10))
    db.add(receipt)
    await db.flush()

    # One putaway task already complete, one pending.
    db.add(
        PutawayTask(
            receipt_line_id=receipt.lines[0].id,
            sku_id=skus[0].id,
            suggested_bin_id=bins[0].id,
            assigned_bin_id=bins[0].id,
            quantity=50,
            status="complete",
        )
    )
    db.add(
        PutawayTask(
            receipt_line_id=receipt.lines[1].id,
            sku_id=skus[3].id,
            suggested_bin_id=bins[4].id,
            quantity=10,
            status="pending",
        )
    )

    # ── Outbound: 3 orders in mixed states ──────────────────────────────
    order_new = Order(order_number="DEMO-ORD-001", warehouse_id=wh.id,
                      customer_name="Bob's Hardware",
                      customer_address="42 Main St", status="new", priority=1)
    order_new.lines.append(OrderLine(sku_id=skus[0].id, quantity_ordered=5))
    order_new.lines.append(OrderLine(sku_id=skus[2].id, quantity_ordered=20))

    order_picking = Order(order_number="DEMO-ORD-002", warehouse_id=wh.id,
                          customer_name="Carol's Crafts",
                          customer_address="7 Oak Ave", status="picking", priority=2)
    order_picking.lines.append(OrderLine(sku_id=skus[1].id, quantity_ordered=3))

    order_done = Order(order_number="DEMO-ORD-003", warehouse_id=wh.id,
                       customer_name="Dave's Depot",
                       customer_address="9 Pine Rd", status="shipped", priority=0)
    order_done.lines.append(OrderLine(sku_id=skus[3].id, quantity_ordered=2,
                                       quantity_picked=2))
    db.add_all([order_new, order_picking, order_done])
    await db.flush()

    # ── PickList for ORD-002 (in-progress) ──────────────────────────────
    picklist = PickList(reference="DEMO-PL-001", warehouse_id=wh.id,
                        order_id=order_picking.id, assigned_to="DEMO-W-001",
                        status="in_progress", strategy="single")
    picklist.lines.append(
        PickListLine(
            sku_id=skus[1].id,
            bin_id=bins[1].id,
            order_line_id=order_picking.lines[0].id,
            quantity=3,
            sequence=0,
        )
    )
    db.add(picklist)

    # ── Workers + shifts ────────────────────────────────────────────────
    workers = [
        Worker(code="DEMO-W-001", name="Alice Picker", role="picker"),
        Worker(code="DEMO-W-002", name="Bob Receiver", role="receiver"),
        Worker(code="DEMO-W-003", name="Cleo Packer", role="packer"),
    ]
    db.add_all(workers)
    await db.flush()

    shift_now = Shift(
        worker_id=workers[0].id,
        warehouse_id=wh.id,
        role="picker",
        scheduled_start=now - timedelta(hours=2),
        scheduled_end=now + timedelta(hours=6),
        actual_start=now - timedelta(hours=2),
        status="active",
    )
    shift_upcoming = Shift(
        worker_id=workers[1].id,
        warehouse_id=wh.id,
        role="receiver",
        scheduled_start=now + timedelta(hours=2),
        scheduled_end=now + timedelta(hours=10),
        status="scheduled",
    )
    db.add_all([shift_now, shift_upcoming])

    # ── Slotting suggestion (mis-placed velocity-A SKU at deep bin) ─────
    db.add(
        SlottingMove(
            warehouse_id=wh.id,
            sku_id=skus[0].id,
            source_bin_id=bins[0].id,
            target_bin_id=bins[2].id,
            quantity=10,
            score=42,
            reason="velocity=A, aisle 1 → 2 (closer to pick face after rebalance)",
        )
    )

    # ── Cycle count showing a -2 variance, ready to apply ───────────────
    db.add(
        CycleCount(
            warehouse_id=wh.id,
            bin_id=bins[3].id,
            sku_id=skus[2].id,
            expected_quantity=4,
            counted_quantity=2,
            variance=-2,
            counted_by="DEMO-W-002",
            notes="Found two bolts loose on the floor — adjustment recommended.",
        )
    )

    # ── Cartons (for dim-weight) ────────────────────────────────────────
    db.add_all([
        CartonType(code="DEMO-CTN-S", name="Small mailer",
                   length_cm=20, width_cm=15, height_cm=10,
                   max_weight_g=3000, cost_cents=45),
        CartonType(code="DEMO-CTN-M", name="Medium box",
                   length_cm=35, width_cm=25, height_cm=20,
                   max_weight_g=10000, cost_cents=120),
        CartonType(code="DEMO-CTN-L", name="Large box",
                   length_cm=60, width_cm=45, height_cm=30,
                   max_weight_g=25000, cost_cents=280),
    ])

    # ── A return ready to be inspected ──────────────────────────────────
    rtn = Return(
        reference="DEMO-RTN-001",
        warehouse_id=wh.id,
        order_id=order_done.id,
        customer_name="Dave's Depot",
        customer_notes="One crate arrived dented — picture attached.",
    )
    rtn.lines.append(
        ReturnLine(
            sku_id=skus[3].id,
            order_line_id=order_done.lines[0].id,
            quantity=1,
            return_reason="damaged",
            condition_reported="damaged",
        )
    )
    db.add(rtn)

    # ── Yard: 2 docks, 1 trailer, 1 inbound appointment ─────────────────
    d1 = DockDoor(warehouse_id=wh.id, number="D-1", kind="inbound")
    d2 = DockDoor(warehouse_id=wh.id, number="D-2", kind="outbound")
    db.add_all([d1, d2])
    await db.flush()

    trailer = Trailer(license_plate="DEMO-TR-001", carrier="Acme Logistics", kind="dry")
    db.add(trailer)
    await db.flush()

    db.add(
        YardAppointment(
            trailer_id=trailer.id,
            warehouse_id=wh.id,
            kind="inbound",
            scheduled_at=now + timedelta(hours=1),
            asn_id=asn.id,
            priority=1,
        )
    )

    await db.commit()
    snap = await gather_status(db, enabled=True)
    snap.credentials = DemoCredentials(
        email=settings.demo_user_email,
        password=settings.demo_user_password,
        name=settings.demo_user_name,
        role=settings.demo_user_role,
    )
    return snap


async def reset_demo(db: AsyncSession) -> DemoStatus:
    """Delete only rows whose markers identify them as demo.

    Order matters because of foreign keys without cascade-on-delete.
    """
    wh = (
        await db.execute(select(Warehouse).where(Warehouse.code == DEMO_WAREHOUSE_CODE))
    ).scalar_one_or_none()
    if wh is not None:
        # Most tables cascade from warehouse_id. We delete those rows that
        # don't, then the warehouse itself which cascades the rest.
        await db.execute(delete(PutawayTask).where(
            PutawayTask.receipt_line_id.in_(
                select(ReceiptLine.id).join(Receipt).where(Receipt.warehouse_id == wh.id)
            )
        ))
        await db.execute(delete(Shift).where(Shift.warehouse_id == wh.id))
        await db.execute(delete(Warehouse).where(Warehouse.id == wh.id))

    # Prefix-scoped, warehouse-independent rows.
    await db.execute(delete(Lot).where(
        Lot.sku_id.in_(select(SKU.id).where(SKU.code.like(f"{DEMO_PREFIX}%")))
    ))
    await db.execute(delete(SKU).where(SKU.code.like(f"{DEMO_PREFIX}%")))
    await db.execute(delete(Worker).where(Worker.code.like(f"{DEMO_PREFIX}%")))
    await db.execute(delete(CartonType).where(CartonType.code.like(f"{DEMO_PREFIX}%")))
    await db.execute(delete(Trailer).where(Trailer.license_plate.like(f"{DEMO_PREFIX}%")))
    await db.execute(
        delete(User).where(User.email == settings.demo_user_email.lower())
    )
    await db.commit()
    return await gather_status(db, enabled=True)
