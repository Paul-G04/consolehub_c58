from uuid import UUID
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Q, Avg, Count
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator

from .models import (
    User, Product, Category, Cart, CartItem,
    Purchase, PurchaseItem, Review
)

from .forms import (
    RegisterForm, LoginForm, ProductForm,
    ProfilePhotoForm, ReviewForm
)


def get_cart_count(user):
    if not user.is_authenticated:
        return 0
    total = CartItem.objects.filter(cart__user=user).aggregate(
        total=Sum("quantity")
    )["total"]
    return total or 0


# =====================================
# INICIO: BÚSQUEDA, FILTROS Y PAGINACIÓN
# =====================================

def home(request):
    search_query = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "").strip()

    products = Product.objects.select_related(
        "owner"
    ).prefetch_related(
        "categories"
    ).filter(
        stock__gt=0
    ).order_by("-created_at")

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if category_id:
        try:
            category_uuid = UUID(category_id)
            products = products.filter(
                categories__id=category_uuid
            ).distinct()
        except (ValueError, TypeError, AttributeError):
            category_id = ""

    categories = Category.objects.order_by("name")

    paginator = Paginator(products, 8)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "search_query": search_query,
        "selected_category": category_id,
        "cart_count": get_cart_count(request.user),
    }

    return render(request, "store/home.html", context)


# =====================================
# REGISTRO
# =====================================

def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)

            messages.success(
                request,
                "Tu cuenta fue creada correctamente."
            )

            return redirect(
                "dashboard" if user.is_seller else "home"
            )
    else:
        form = RegisterForm()

    return render(request, "store/register.html", {
        "form": form,
        "cart_count": 0,
    })


# =====================================
# INICIAR SESIÓN
# =====================================

class CustomLoginView(LoginView):
    template_name = "store/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        if self.request.user.is_staff or self.request.user.is_superuser:
            return "/admin-dashboard/"

        if self.request.user.is_seller:
            return "/dashboard/"

        return "/"


# =====================================
# CERRAR SESIÓN
# =====================================

class CustomLogoutView(LogoutView):
    next_page = "home"


# =====================================
# PANEL ADMINISTRATIVO
# =====================================

@login_required
def admin_dashboard(request):
    if not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden(
            "No tienes permisos para acceder al panel administrativo."
        )

    context = {
        "total_users": User.objects.count(),
        "total_products": Product.objects.count(),
        "total_categories": Category.objects.count(),
        "total_carts": Cart.objects.count(),

        "recent_users": User.objects.order_by("-date_joined")[:5],

        "recent_products": Product.objects.select_related(
            "owner"
        ).prefetch_related(
            "categories"
        ).order_by("-created_at")[:5],

        "categories": Category.objects.order_by("name"),
        "cart_count": get_cart_count(request.user),
    }

    return render(
        request,
        "store/admin_dashboard.html",
        context
    )


# =====================================
# PANEL DEL VENDEDOR
# =====================================

@login_required
def dashboard(request):
    if not request.user.is_seller:
        return HttpResponseForbidden(
            "No tienes permisos para acceder al panel de vendedor."
        )

    products = Product.objects.filter(
        owner=request.user
    ).prefetch_related(
        "categories"
    ).order_by("-created_at")

    total_stock = products.aggregate(
        total=Sum("stock")
    )["total"] or 0

    context = {
        "products": products,
        "total_products": products.count(),
        "total_stock": total_stock,
        "cart_count": get_cart_count(request.user),
    }

    return render(
        request,
        "store/dashboard.html",
        context
    )


# =====================================
# CREAR PRODUCTO
# =====================================

@login_required
def product_create(request):
    if not request.user.is_seller:
        return HttpResponseForbidden(
            "Solo los vendedores pueden publicar productos."
        )

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)

        if form.is_valid():
            product = form.save(commit=False)
            product.owner = request.user
            product.save()
            form.save_m2m()

            messages.success(
                request,
                "¡Tu producto fue publicado correctamente!"
            )

            return redirect("dashboard")
    else:
        form = ProductForm()

    return render(request, "store/product_form.html", {
        "form": form,
        "title": "Publicar producto",
        "button_text": "Publicar producto",
        "cart_count": get_cart_count(request.user),
    })


# =====================================
# EDITAR PRODUCTO
# =====================================

@login_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if product.owner != request.user:
        return HttpResponseForbidden(
            "No puedes modificar productos de otro vendedor."
        )

    if request.method == "POST":
        form = ProductForm(
            request.POST,
            request.FILES,
            instance=product
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Producto actualizado correctamente."
            )

            return redirect("dashboard")
    else:
        form = ProductForm(instance=product)

    return render(request, "store/product_form.html", {
        "form": form,
        "title": "Editar producto",
        "button_text": "Guardar cambios",
        "cart_count": get_cart_count(request.user),
    })


# =====================================
# ELIMINAR PRODUCTO
# =====================================

@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if product.owner != request.user:
        return HttpResponseForbidden(
            "No puedes eliminar productos de otro vendedor."
        )

    if request.method == "POST":
        product.delete()

        messages.success(
            request,
            "Producto eliminado correctamente."
        )

        return redirect("dashboard")

    return render(
        request,
        "store/product_confirm_delete.html",
        {
            "product": product,
            "cart_count": get_cart_count(request.user),
        }
    )


# =====================================
# FUNCIONES DEL CARRITO
# =====================================

def get_user_cart(user):
    cart, created = Cart.objects.get_or_create(
        user=user
    )
    return cart


@login_required
def cart_detail(request):
    cart = get_user_cart(request.user)

    items = list(
        CartItem.objects.filter(
            cart=cart
        ).select_related(
            "product",
            "product__owner"
        ).prefetch_related(
            "product__categories"
        )
    )

    cart_total = sum((item.subtotal for item in items), Decimal("0.00"))
    cart_count = sum(item.quantity for item in items)

    return render(request, "store/cart_detail.html", {
        "cart": cart,
        "items": items,
        "cart_total": cart_total,
        "cart_count": cart_count,
    })


@login_required
@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id
    )

    if product.owner_id == request.user.id:
        messages.error(
            request,
            "No puedes agregar tus propios productos al carrito."
        )
        return redirect(request.META.get("HTTP_REFERER") or "home")

    if product.stock <= 0:
        messages.error(
            request,
            "Este producto no tiene existencias disponibles."
        )
        return redirect(request.META.get("HTTP_REFERER") or "home")

    with transaction.atomic():
        cart = get_user_cart(request.user)
        cart_item, created = CartItem.objects.select_for_update().get_or_create(
            cart=cart,
            product=product,
            defaults={"quantity": 1}
        )

        if not created:
            if cart_item.quantity >= product.stock:
                messages.warning(
                    request,
                    f"Ya tienes el máximo disponible ({product.stock}) de {product.name} en tu carrito."
                )
                return redirect("cart_detail")

            cart_item.quantity += 1
            cart_item.save(update_fields=["quantity"])

    messages.success(
        request,
        f"¡{product.name} se agregó a tu carrito!"
    )

    return redirect("cart_detail")


@login_required
@require_POST
def update_cart_item(request, item_id):
    item = get_object_or_404(
        CartItem,
        id=item_id,
        cart__user=request.user
    )

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        messages.error(
            request,
            "Ingresa una cantidad válida."
        )
        return redirect("cart_detail")

    if quantity <= 0:
        item.delete()
        messages.success(
            request,
            "Producto eliminado del carrito."
        )

    elif quantity > item.product.stock:
        messages.error(
            request,
            f"Solo hay {item.product.stock} unidades disponibles."
        )

    else:
        item.quantity = quantity
        item.save(update_fields=["quantity"])

        messages.success(
            request,
            "Cantidad actualizada correctamente."
        )

    return redirect("cart_detail")


@login_required
@require_POST
def remove_from_cart(request, item_id):
    item = get_object_or_404(
        CartItem,
        id=item_id,
        cart__user=request.user
    )

    item.delete()

    messages.success(
        request,
        "Producto eliminado del carrito."
    )

    return redirect("cart_detail")


# =====================================
# COMPRAR LOS PRODUCTOS DEL CARRITO
# =====================================

@login_required
@require_POST
def checkout(request):
    cart = get_user_cart(request.user)

    with transaction.atomic():
        cart_items = list(
            CartItem.objects.select_related(
                "product",
                "product__owner"
            ).filter(cart=cart)
        )

        if not cart_items:
            messages.error(
                request,
                "Tu carrito está vacío."
            )
            return redirect("cart_detail")

        locked_products = {}

        for item in cart_items:
            product = Product.objects.select_for_update().get(
                pk=item.product_id
            )

            locked_products[product.id] = product

            if product.stock < item.quantity:
                messages.error(
                    request,
                    f"No hay existencias suficientes de {product.name}. "
                    f"Disponibles: {product.stock}."
                )
                return redirect("cart_detail")

            if product.owner_id == request.user.id:
                messages.error(
                    request,
                    f"No puedes comprar tu propio producto: {product.name}."
                )
                return redirect("cart_detail")

        purchase = Purchase.objects.create(
            buyer=request.user,
            total=Decimal("0.00")
        )

        total = Decimal("0.00")

        for item in cart_items:
            product = locked_products[item.product_id]

            subtotal = product.price * item.quantity

            PurchaseItem.objects.create(
                purchase=purchase,
                product=product,
                product_name=product.name,
                seller=product.owner,
                seller_name=product.owner.username,
                quantity=item.quantity,
                unit_price=product.price,
                subtotal=subtotal
            )

            product.stock -= item.quantity
            product.save(update_fields=["stock"])

            total += subtotal

        purchase.total = total
        purchase.save(update_fields=["total"])

        CartItem.objects.filter(cart=cart).delete()

    messages.success(
        request,
        "¡Compra realizada! Aquí tienes tu recibo."
    )

    return redirect(
        "purchase_receipt",
        purchase_id=purchase.id
    )


# =====================================
# RECIBO DE COMPRA
# =====================================

@login_required
def purchase_receipt(request, purchase_id):
    purchase = get_object_or_404(
        Purchase.objects.prefetch_related("items"),
        id=purchase_id,
        buyer=request.user
    )

    return render(request, "store/purchase_receipt.html", {
        "purchase": purchase,
        "items": purchase.items.all(),
        "cart_count": get_cart_count(request.user),
    })


# =====================================
# MI PERFIL
# =====================================

@login_required
def profile(request):
    if request.method == "POST":
        form = ProfilePhotoForm(
            request.POST,
            request.FILES,
            instance=request.user
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Tu foto de perfil se actualizó correctamente."
            )

            return redirect("profile")
    else:
        form = ProfilePhotoForm(instance=request.user)

    if request.user.is_seller:
        products = Product.objects.filter(
            owner=request.user
        ).order_by("-created_at")

        reviews = Review.objects.filter(
            seller=request.user
        ).select_related("author")

        rating = reviews.aggregate(
            average=Avg("rating"),
            total=Count("id")
        )

        purchases = Purchase.objects.none()

    else:
        products = Product.objects.none()
        reviews = Review.objects.none()

        rating = {
            "average": None,
            "total": 0
        }

        purchases = Purchase.objects.filter(
            buyer=request.user
        ).prefetch_related("items")

    return render(request, "store/profile.html", {
        "form": form,
        "products": products,
        "reviews": reviews,
        "rating": rating,
        "purchases": purchases,
        "cart_count": get_cart_count(request.user),
    })


# =====================================
# PERFIL PÚBLICO DEL VENDEDOR
# =====================================

def seller_profile(request, user_id):
    seller = get_object_or_404(
        User,
        id=user_id,
        is_seller=True
    )

    products = Product.objects.filter(
        owner=seller,
        stock__gt=0
    ).prefetch_related("categories").order_by("-created_at")

    reviews = Review.objects.filter(
        seller=seller
    ).select_related("author")

    rating = reviews.aggregate(
        average=Avg("rating"),
        total=Count("id")
    )

    review_form = ReviewForm()

    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.id == seller.id:
            messages.error(
                request,
                "No puedes publicar una reseña sobre tu propio perfil."
            )
            return redirect(
                "seller_profile",
                user_id=seller.id
            )

        has_purchased = PurchaseItem.objects.filter(
            purchase__buyer=request.user,
            seller=seller
        ).exists()

        if not has_purchased:
            messages.error(
                request,
                "Debes haber comprado un producto de este vendedor "
                "para poder dejar una reseña."
            )
            return redirect(
                "seller_profile",
                user_id=seller.id
            )

        review_form = ReviewForm(request.POST)

        if review_form.is_valid():
            Review.objects.update_or_create(
                seller=seller,
                author=request.user,
                defaults={
                    "rating": review_form.cleaned_data["rating"],
                    "comment": review_form.cleaned_data["comment"]
                }
            )

            messages.success(
                request,
                "Tu opinión se publicó correctamente."
            )

            return redirect(
                "seller_profile",
                user_id=seller.id
            )

    return render(request, "store/seller_profile.html", {
        "seller": seller,
        "products": products,
        "reviews": reviews,
        "rating": rating,
        "review_form": review_form,
        "cart_count": get_cart_count(request.user),
    })