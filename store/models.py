import os
import uuid
from decimal import Decimal

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator


def unique_product_image_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"products/{uuid.uuid4().hex}{ext}"


def unique_profile_photo_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"profile_photos/{uuid.uuid4().hex}{ext}"


class User(AbstractUser):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    email = models.EmailField(
        unique=True,
        verbose_name="Correo electrónico"
    )

    is_seller = models.BooleanField(
        default=False,
        verbose_name="Es vendedor"
    )

    postal_code = models.CharField(
        max_length=10,
        blank=True,
        verbose_name="Código postal"
    )

    profile_photo = models.ImageField(
        upload_to=unique_profile_photo_path,
        blank=True,
        null=True,
        verbose_name="Foto de perfil"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return self.email


class Category(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Nombre"
    )

    description = models.TextField(
        blank=True,
        verbose_name="Descripción"
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"


class Product(models.Model):
    CONDITIONS = [
        ("new", "Nuevo"),
        ("used", "Usado"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    name = models.CharField(
        max_length=200,
        verbose_name="Nombre del producto"
    )

    image = models.ImageField(
        upload_to=unique_product_image_path,
        blank=True,
        null=True,
        verbose_name="Fotografía"
    )

    description = models.TextField(
        verbose_name="Descripción"
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        verbose_name="Precio"
    )

    condition = models.CharField(
        max_length=10,
        choices=CONDITIONS,
        default="used",
        verbose_name="Estado"
    )

    stock = models.PositiveIntegerField(
        default=1,
        verbose_name="Existencias"
    )

    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="products",
        verbose_name="Vendedor"
    )

    categories = models.ManyToManyField(
        Category,
        related_name="products",
        blank=True,
        verbose_name="Categorías"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"


class Cart(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="cart",
        verbose_name="Usuario"
    )

    products = models.ManyToManyField(
        Product,
        through="CartItem",
        related_name="carts",
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Carrito de {self.user.email}"

    class Meta:
        verbose_name = "Carrito"
        verbose_name_plural = "Carritos"

    @property
    def total(self):
        return sum(
            (item.subtotal for item in self.items.select_related("product")),
            Decimal("0.00")
        )


class CartItem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="cart_items"
    )

    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="Cantidad"
    )

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    @property
    def subtotal(self):
        return self.product.price * self.quantity

    class Meta:
        verbose_name = "Producto del carrito"
        verbose_name_plural = "Productos del carrito"

        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product"],
                name="unique_product_per_cart"
            )
        ]


class Purchase(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    buyer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="purchases"
    )

    purchased_at = models.DateTimeField(auto_now_add=True)

    total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    class Meta:
        ordering = ["-purchased_at"]
        verbose_name = "Compra"
        verbose_name_plural = "Compras"

    def __str__(self):
        return f"Compra {self.id} - {self.buyer.username}"


class PurchaseItem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    purchase = models.ForeignKey(
        Purchase,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_items"
    )

    product_name = models.CharField(max_length=200)

    seller = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sold_purchase_items"
    )

    seller_name = models.CharField(max_length=150)

    quantity = models.PositiveIntegerField()

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    class Meta:
        verbose_name = "Artículo comprado"
        verbose_name_plural = "Artículos comprados"

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Review(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    seller = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="received_reviews"
    )

    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="written_reviews"
    )

    rating = models.PositiveSmallIntegerField(
        choices=[
            (1, "1 estrella"),
            (2, "2 estrellas"),
            (3, "3 estrellas"),
            (4, "4 estrellas"),
            (5, "5 estrellas"),
        ],
        validators=[MinValueValidator(1)]
    )

    comment = models.TextField(
        max_length=1000,
        verbose_name="Opinión"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Reseña"
        verbose_name_plural = "Reseñas"

        constraints = [
            models.UniqueConstraint(
                fields=["seller", "author"],
                name="unique_review_per_seller_author"
            )
        ]

    def __str__(self):
        return f"{self.rating}/5 - {self.seller.username}"