
from django.urls import path
from . import views


urlpatterns = [
    path("", views.home, name="home"),

    # Autenticación
    path("registro/", views.register, name="register"),
    path("login/", views.CustomLoginView.as_view(), name="login"),
    path("logout/", views.CustomLogoutView.as_view(), name="logout"),

    # Paneles
    path(
        "admin-dashboard/",
        views.admin_dashboard,
        name="admin_dashboard"
    ),

    path(
        "dashboard/",
        views.dashboard,
        name="dashboard"
    ),

    # Productos
    path(
        "products/create/",
        views.product_create,
        name="product_create"
    ),

    path(
        "products/<uuid:pk>/edit/",
        views.product_update,
        name="product_update"
    ),

    path(
        "products/<uuid:pk>/delete/",
        views.product_delete,
        name="product_delete"
    ),

    # Carrito
    path(
        "cart/",
        views.cart_detail,
        name="cart_detail"
    ),

    path(
        "cart/add/<uuid:product_id>/",
        views.add_to_cart,
        name="add_to_cart"
    ),

    path(
        "cart/update/<uuid:item_id>/",
        views.update_cart_item,
        name="update_cart_item"
    ),

    path(
        "cart/remove/<uuid:item_id>/",
        views.remove_from_cart,
        name="remove_from_cart"
    ),

    # Comprar y recibos
    path(
        "cart/checkout/",
        views.checkout,
        name="checkout"
    ),

    path(
        "compras/<uuid:purchase_id>/recibo/",
        views.purchase_receipt,
        name="purchase_receipt"
    ),

    # Perfiles
    path(
        "perfil/",
        views.profile,
        name="profile"
    ),

    path(
        "vendedor/<uuid:user_id>/",
        views.seller_profile,
        name="seller_profile"
    ),
]
