from datetime import datetime, timezone
from . import db


def utcnow():
    return datetime.now(timezone.utc)


class Setting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=False, default='')


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(80), nullable=False, default='Clothing')
    product_type = db.Column(db.String(80), nullable=False, default='Product')
    description = db.Column(db.Text, default='')
    price = db.Column(db.Float, nullable=False, default=0)
    unit_label = db.Column(db.String(40), default='item')
    stock = db.Column(db.Float, nullable=False, default=0)
    sizes = db.Column(db.String(200), default='')
    colors = db.Column(db.String(200), default='')
    image = db.Column(db.String(500), default='')
    external_image = db.Column(db.String(500), default='')
    featured = db.Column(db.Boolean, default=False)
    custom_order = db.Column(db.Boolean, default=False)
    archived = db.Column(db.Boolean, default=False)
    loves = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), unique=True, nullable=False)
    customer_name = db.Column(db.String(180), nullable=False)
    phone = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(180), default='')
    address = db.Column(db.Text, default='')
    total = db.Column(db.Float, nullable=False, default=0)
    payment_reference = db.Column(db.String(180), default='')
    payment_status = db.Column(db.String(40), default='Pending')
    order_status = db.Column(db.String(40), default='Pending')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    items = db.relationship('OrderItem', backref='order', cascade='all, delete-orphan')


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=True)
    product_name = db.Column(db.String(180), nullable=False)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=1)
    variant = db.Column(db.String(180), default='')
    product = db.relationship('Product')


class SiteVisit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    visitor_key = db.Column(db.String(80), nullable=False, index=True)
    visit_date = db.Column(db.String(10), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    __table_args__ = (db.UniqueConstraint('visitor_key', 'visit_date', name='uq_luxhari_daily_visitor'),)


class Advert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    subtitle = db.Column(db.String(300), default='')
    media_file = db.Column(db.String(500), nullable=False)
    media_type = db.Column(db.String(20), default='image')
    runway = db.Column(db.Boolean, default=False)
    transition = db.Column(db.String(20), default='fade')
    starts_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ends_at = db.Column(db.DateTime(timezone=True), nullable=True)
    link_url = db.Column(db.String(500), default='')
    active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class CustomerMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False, default='Guest')
    email = db.Column(db.String(180), nullable=False)
    subject = db.Column(db.String(220), default='Website enquiry')
    message = db.Column(db.Text, nullable=False)
    reply = db.Column(db.Text, default='')
    status = db.Column(db.String(30), default='New')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class WebsiteLead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), default='Guest')
    phone = db.Column(db.String(60), default='')
    email = db.Column(db.String(180), default='')
    project_type = db.Column(db.String(180), nullable=False)
    pages = db.Column(db.String(180), default='')
    features = db.Column(db.String(500), default='')
    budget = db.Column(db.String(100), default='')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
