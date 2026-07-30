import os
import base64
import uuid as _uuid
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash, jsonify
)
from data.product_store import ProductStore
from data.order_store import OrderStore
from data.user_store import UserStore
from config import STORAGE_DIR, ESEWA_MERCHANT_CODE, ESEWA_SECRET, ESEWA_PAYMENT_URL, ESEWA_VERIFY_URL
from auth.esewa import build_payment_fields, decode_callback, verify_response_signature, check_transaction_status
from auth.security import validate_csrf, sanitize
from auth.encryption import decrypt

shop_bp = Blueprint("shop", __name__, url_prefix="/shop")

product_store = ProductStore()
order_store = OrderStore()
user_store = UserStore()


# ── helpers ──────────────────────────────────────────────────────────────────

def _cart() -> dict:
    return session.setdefault("cart", {})

def _cart_count() -> int:
    return sum(item["qty"] for item in _cart().values())

def _cart_total() -> float:
    return round(sum(item["price"] * item["qty"] for item in _cart().values()), 2)

def _login_required():
    if "username" not in session:
        flash("Please log in to continue.", "danger")
        return redirect(url_for("login"))
    return None


# ── product listing ───────────────────────────────────────────────────────────

@shop_bp.route("/")
def listing():
    category = request.args.get("category", "")
    search   = request.args.get("search", "").strip()
    products   = product_store.get_all(category=category or None, search=search or None)
    categories = product_store.get_categories()
    return render_template(
        "shop/listing.html",
        products=products,
        categories=categories,
        selected_category=category,
        search=search,
        cart_count=_cart_count(),
    )


# ── product detail ────────────────────────────────────────────────────────────

@shop_bp.route("/product/<product_id>")
def product_detail(product_id):
    product = product_store.get_by_id(product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("shop.listing"))
    return render_template("shop/product.html", product=product, cart_count=_cart_count())


# ── cart ──────────────────────────────────────────────────────────────────────

@shop_bp.route("/cart/add", methods=["POST"])
def cart_add():
    validate_csrf()
    product_id = request.form.get("product_id", "").strip()
    qty        = int(request.form.get("qty", 1))
    product    = product_store.get_by_id(product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("shop.listing"))

    if product["stock"] < 1:
        flash("This product is out of stock.", "danger")
        return redirect(url_for("shop.product_detail", product_id=product_id))

    cart = _cart()
    if product_id in cart:
        cart[product_id]["qty"] = min(cart[product_id]["qty"] + qty, product["stock"])
    else:
        cart[product_id] = {
            "name":      product["name"],
            "price":     product["price"],
            "qty":       qty,
            "image_url": product.get("image_url", ""),
        }
    session.modified = True
    flash(f"'{product['name']}' added to cart.", "success")
    return redirect(request.referrer or url_for("shop.listing"))


@shop_bp.route("/cart")
def cart():
    cart  = _cart()
    total = _cart_total()
    return render_template("shop/cart.html", cart=cart, total=total, cart_count=_cart_count())


@shop_bp.route("/cart/update", methods=["POST"])
def cart_update():
    validate_csrf()
    product_id = request.form.get("product_id", "")
    qty        = int(request.form.get("qty", 1))
    cart       = _cart()
    if product_id in cart:
        if qty <= 0:
            del cart[product_id]
        else:
            cart[product_id]["qty"] = qty
        session.modified = True
    return redirect(url_for("shop.cart"))


@shop_bp.route("/cart/remove", methods=["POST"])
def cart_remove():
    validate_csrf()
    product_id = request.form.get("product_id", "")
    cart       = _cart()
    cart.pop(product_id, None)
    session.modified = True
    flash("Item removed from cart.", "info")
    return redirect(url_for("shop.cart"))


# ── checkout ──────────────────────────────────────────────────────────────────

@shop_bp.route("/checkout", methods=["GET", "POST"])
def checkout():
    redir = _login_required()
    if redir:
        return redir

    cart  = _cart()
    if not cart:
        flash("Your cart is empty.", "info")
        return redirect(url_for("shop.listing"))

    total = _cart_total()

    if request.method == "POST":
        validate_csrf()
        full_name      = request.form.get("full_name", "").strip()
        address        = request.form.get("address", "").strip()
        city           = request.form.get("city", "").strip()
        phone          = request.form.get("phone", "").strip()
        payment_method = request.form.get("payment_method", "cod")
        sanitize(full_name, address, city, phone)

        errors = {}
        if not full_name: errors["full_name"] = "Full name is required"
        if not address:   errors["address"]   = "Address is required"
        if not city:      errors["city"]       = "City is required"
        if not phone:     errors["phone"]      = "Phone is required"

        if errors:
            return render_template("shop/checkout.html", cart=cart, total=total,
                                   errors=errors, form=request.form, cart_count=_cart_count())

        # Decrement stock
        for pid, item in cart.items():
            product_store.decrement_stock(pid, item["qty"])

        lines = [
            {"product_id": pid, "name": item["name"],
             "price": item["price"], "qty": item["qty"]}
            for pid, item in cart.items()
        ]
        shipping = {"full_name": full_name, "address": address,
                    "city": city, "phone": phone}

        if payment_method == "esewa":
            transaction_uuid = str(_uuid.uuid4())
            order_id = order_store.create(
                username=session["username"],
                items=lines,
                total=total,
                shipping=shipping,
                payment_method="esewa",
                transaction_uuid=transaction_uuid,
            )
            session.pop("cart", None)

            success_url = request.host_url.rstrip("/") + url_for("shop.esewa_success")
            failure_url = request.host_url.rstrip("/") + url_for("shop.esewa_failure")
            fields = build_payment_fields(
                total_amount=total,
                transaction_uuid=transaction_uuid,
                product_code=ESEWA_MERCHANT_CODE,
                secret=ESEWA_SECRET,
                success_url=success_url,
                failure_url=failure_url,
            )
            return render_template(
                "shop/esewa_redirect.html",
                esewa_url=ESEWA_PAYMENT_URL,
                fields=fields,
                cart_count=0,
            )

        # Cash on Delivery
        order_id = order_store.create(
            username=session["username"],
            items=lines,
            total=total,
            shipping=shipping,
            payment_method="cod",
        )
        session.pop("cart", None)
        flash("Order placed successfully!", "success")
        return redirect(url_for("shop.order_detail", order_id=order_id))

    return render_template("shop/checkout.html", cart=cart, total=total,
                           errors={}, form={}, cart_count=_cart_count())


# ── eSewa callbacks ───────────────────────────────────────────────────────────

@shop_bp.route("/esewa/success")
def esewa_success():
    data_b64 = request.args.get("data", "")
    if not data_b64:
        flash("Payment response missing.", "danger")
        return redirect(url_for("shop.listing"))

    payload = decode_callback(data_b64)
    if not payload:
        flash("Malformed payment response.", "danger")
        return redirect(url_for("shop.listing"))

    # 1. Verify eSewa's signature on the callback
    if not verify_response_signature(payload, ESEWA_SECRET):
        flash("Payment verification failed (signature mismatch).", "danger")
        return redirect(url_for("shop.listing"))

    transaction_uuid = payload.get("transaction_uuid", "")
    transaction_code = payload.get("transaction_code", "")
    status           = payload.get("status", "")

    # 2. Confirm with eSewa's status API
    order = order_store.get_by_transaction_uuid(transaction_uuid)
    if not order:
        flash("Order not found for this transaction.", "danger")
        return redirect(url_for("shop.orders"))

    api_result = check_transaction_status(
        transaction_uuid=transaction_uuid,
        total_amount=order["total"],
        product_code=ESEWA_MERCHANT_CODE,
        verify_url=ESEWA_VERIFY_URL,
    )

    if api_result and api_result.get("status") == "COMPLETE":
        order_store.update_payment(
            order["id"],
            payment_status="paid",
            transaction_code=transaction_code,
            order_status="confirmed",
        )
        flash("Payment successful! Your order is confirmed.", "success")
    else:
        order_store.update_payment(
            order["id"],
            payment_status="failed",
            transaction_code=transaction_code,
            order_status="payment_failed",
        )
        flash("Payment could not be verified. Please contact support.", "danger")

    return redirect(url_for("shop.order_detail", order_id=order["id"]))


@shop_bp.route("/esewa/failure")
def esewa_failure():
    data_b64 = request.args.get("data", "")
    transaction_uuid = ""

    if data_b64:
        payload = decode_callback(data_b64)
        if payload:
            transaction_uuid = payload.get("transaction_uuid", "")

    if transaction_uuid:
        order = order_store.get_by_transaction_uuid(transaction_uuid)
        if order:
            order_store.update_payment(
                order["id"],
                payment_status="failed",
                order_status="payment_failed",
            )
            flash("Payment was cancelled or failed.", "danger")
            return redirect(url_for("shop.order_detail", order_id=order["id"]))

    flash("Payment was cancelled.", "warning")
    return redirect(url_for("shop.cart"))


# ── orders ────────────────────────────────────────────────────────────────────

@shop_bp.route("/orders")
def orders():
    redir = _login_required()
    if redir:
        return redir
    user_orders = order_store.get_by_user(session["username"])
    return render_template("shop/orders.html", orders=user_orders, cart_count=_cart_count())


@shop_bp.route("/profile")
def profile():
    redir = _login_required()
    if redir:
        return redir
    username = session["username"]
    user_data = user_store.get_user(username)
    if not user_data:
        return redirect(url_for("login"))

    profile_img_b64 = ""
    profile_path = user_data.get("profile_image", "")
    if profile_path:
        full_path = os.path.join(STORAGE_DIR, profile_path)
        if os.path.exists(full_path):
            with open(full_path, "rb") as f:
                profile_img_b64 = base64.b64encode(f.read()).decode("utf-8")

    user_data["email"]   = decrypt(user_data.get("email", ""))
    user_data["contact"] = decrypt(user_data.get("contact", ""))
    return render_template("shop/profile.html", username=username,
                           user=user_data, profile_img=profile_img_b64,
                           cart_count=_cart_count())


@shop_bp.route("/orders/<order_id>")
def order_detail(order_id):
    redir = _login_required()
    if redir:
        return redir
    order = order_store.get_by_id(order_id)
    if not order or order["username"] != session["username"]:
        flash("Order not found.", "danger")
        return redirect(url_for("shop.orders"))
    return render_template("shop/order_detail.html", order=order, cart_count=_cart_count())
