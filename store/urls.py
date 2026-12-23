
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Home
    path('', views.home, name='home'),

    # Products
    path('products/', views.product_list, name='products'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),

    # Cart
    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart, name='cart'),
    path('remove-from-cart/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('update-cart/<int:product_id>/', views.update_cart, name='update_cart'),

    # Checkout and Orders
    path('checkout/', views.checkout, name='checkout'),
    path('place-order/', views.place_order, name='place_order'),
    path('order-history/', views.order_history, name='order_history'),
    path(
    'download-invoice/<int:order_id>/',
    views.download_invoice,
    name='download_invoice'
),

    # Categories
    path('categories/', views.category_list, name='categories'),
    path('category/<int:category_id>/', views.category_products, name='category_products'),

    # Wishlist
    path('add-to-wishlist/<int:product_id>/', views.add_to_wishlist, name='add_to_wishlist'),
    path('wishlist/', views.wishlist, name='wishlist'),
    path('remove-from-wishlist/<int:product_id>/', views.remove_from_wishlist, name='remove_from_wishlist'),

    # Customer Account
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('change-password/', views.change_password, name='change_password'),

    # Forgot Password
    path('forgot-password/', views.forgot_password, name='forgot_password'),

    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='store/password_reset_confirm.html',
            success_url='/reset/done/'
        ),
        name='password_reset_confirm'
    ),

    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='store/password_reset_complete.html'
        ),
        name='password_reset_complete'
    ),

    path('contact/', views.contact, name='contact'),

    path('add-review/<int:product_id>/', views.add_review, name='add_review'),

    path('edit-review/<int:review_id>/', views.edit_review, name='edit_review'),

    path(
    'delete-review/<int:review_id>/',
    views.delete_review,
    name='delete_review'
    ),

    path(
    'cancel-order/<int:order_id>/',
    views.cancel_order,
    name='cancel_order'
),
]
