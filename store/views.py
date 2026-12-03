
from uuid import UUID

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.db.models import Sum, Q
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator

from .models import User, Product, Category, Cart, CartItem
from .forms import RegisterForm, LoginForm, ProductForm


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
    ).order_by("-created_at")

    # Búsqueda por nombre o descripción
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    # Filtro por categoría
    if category_id:
        try:
            category_uuid = UUID(category_id)
            products = products.filter(
                categories__id=category_uuid
            ).distinct()
        except (ValueError, TypeError, AttributeError):
            category_id = ""

    categories = Category.objects.order_by("name")

    # Mostrar 6 productos por página
    paginator = Paginator(products, 6)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "search_query": search_query,
        "selected_category": category_id,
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

            return redirect("dashboard" if user.is_seller else "home")
    else:
        form = RegisterForm()

    return render(request, "store/register.html", {
        "form": form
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
# PANEL ADMINISTRATIVO GENERAL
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
    }

    return render(
        request,
        "store/admin_dashboard.html",
        context
    )


# =====================================
# PANEL DEL VENDEDOR: MI TIENDA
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
        "button_text": "Publicar producto"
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
        "button_text": "Guardar cambios"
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
        {"product": product}
    )


# =====================================
# FUNCIONES DEL CARRITO
# =====================================

def get_user_cart(user):
    cart, created = Cart.objects.get_or_create(
        user=user
    )
    return cart


# =====================================
# VER CARRITO
# =====================================

@login_required
def cart_detail(request):

    cart = get_user_cart(request.user)

    items = CartItem.objects.filter(
        cart=cart
    ).select_related(
        "product",
        "product__owner"
    ).prefetch_related(
        "product__categories"
    )

    return render(request, "store/cart_detail.html", {
        "cart": cart,
        "items": items
    })


# =====================================
# AGREGAR PRODUCTO AL CARRITO
# =====================================

@login_required
@require_POST
def add_to_cart(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    cart = get_user_cart(request.user)

    if product.stock <= 0:
        messages.error(
            request,
            "Este producto no tiene existencias disponibles."
        )
        return redirect("home")

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={"quantity": 1}
    )

    if not created:
        if cart_item.quantity >= product.stock:
            messages.warning(
                request,
                "No hay más existencias disponibles."
            )
            return redirect("cart_detail")

        cart_item.quantity += 1
        cart_item.save()

    messages.success(
        request,
        f"{product.name} se agregó a tu carrito."
    )

    return redirect("cart_detail")


# =====================================
# ACTUALIZAR CANTIDAD
# =====================================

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
        item.save()

        messages.success(
            request,
            "Cantidad actualizada correctamente."
        )

    return redirect("cart_detail")


# =====================================
# ELIMINAR PRODUCTO DEL CARRITO
# =====================================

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
