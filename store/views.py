
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required

from .models import Category, Product, Order, OrderItem, ContactMessage, Review
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordResetForm
from django.db.models import Avg, Count
from django.db import transaction

from reportlab.pdfgen import canvas
from django.http import HttpResponse
from django.core.paginator import Paginator


# Home Page
def home(request):

    products = Product.objects.filter(available=True).annotate(
        average_rating=Avg('reviews__rating'),
        total_reviews=Count('reviews')
    ).order_by('-id')[:8]

    categories = Category.objects.all()

    return render(request, 'store/home.html', {
        'products': products,
        'categories': categories
    })


# Product List with Search, Filter and Sorting


# Product List with Search, Category Filter, Price Filter, Sorting and Pagination

def product_list(request):

    products = Product.objects.filter(available=True).annotate(
        average_rating=Avg('reviews__rating'),
        total_reviews=Count('reviews')
    )

    # Get filter values
    search = request.GET.get('search')
    category_id = request.GET.get('category')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    sort_by = request.GET.get('sort_by')

    # Search Filter
    if search:
        products = products.filter(name__icontains=search)

    # Category Filter
    if category_id:
        products = products.filter(category_id=category_id)

    # Minimum Price Filter
    if min_price:
        products = products.filter(price__gte=min_price)

    # Maximum Price Filter
    if max_price:
        products = products.filter(price__lte=max_price)

    # Sorting
    if sort_by == 'low_to_high':
        products = products.order_by('price')

    elif sort_by == 'high_to_low':
        products = products.order_by('-price')

    elif sort_by == 'name':
        products = products.order_by('name')

    else:
        products = products.order_by('id')

    # Get Categories
    categories = Category.objects.all()

    # Pagination
    paginator = Paginator(products, 8)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

    return render(request, 'store/products.html', {
        'products': page_obj,
        'page_obj': page_obj,
        'categories': categories
    })


def product_detail(request, product_id):

    product = get_object_or_404(Product, id=product_id)

    reviews = Review.objects.filter(product=product).order_by('-created_at')

    rating_data = Review.objects.filter(product=product).aggregate(
        average_rating=Avg('rating'),
        total_reviews=Count('id')
    )

    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'average_rating': rating_data['average_rating'],
        'total_reviews': rating_data['total_reviews']
    })

# Add to Cart


# Add to Cart
def add_to_cart(request, product_id):

    product = get_object_or_404(Product, id=product_id)

    if product.stock <= 0:
        messages.error(request, 'Product is out of stock.')
        return redirect('products')

    cart = request.session.get('cart', {})
    product_id = str(product_id)

    if product_id in cart:

        current_quantity = int(cart[product_id]['quantity'])

        if current_quantity < product.stock:
            cart[product_id]['quantity'] = current_quantity + 1
        else:
            messages.warning(request, 'Available stock limit reached.')
            return redirect('cart')

    else:

        cart[product_id] = {
            'name': product.name,
            'price': str(product.price),
            'quantity': 1,
            'image': product.image.url if product.image else ''
        }

    request.session['cart'] = cart
    request.session.modified = True

    messages.success(request, 'Product added to cart!')

    return redirect('cart')



# Cart Page
def cart(request):

    cart_items = request.session.get('cart', {})

    cart_products = []
    total_price = Decimal('0.00')

    for product_id, item in cart_items.items():

        product = Product.objects.filter(id=product_id).first()

        if product is None:
            continue

        quantity = int(item['quantity'])

        # Calculate discounted price
        discounted_price = product.get_discounted_price()

        # Calculate subtotal
        subtotal = discounted_price * quantity

        cart_products.append({
            'product': product,
            'quantity': quantity,
            'discounted_price': discounted_price,
            'subtotal': subtotal
        })

        total_price += subtotal

    return render(request, 'store/cart.html', {
        'cart_products': cart_products,
        'total_price': total_price
    })



# Remove from Cart
def remove_from_cart(request, product_id):
    cart = request.session.get('cart', {})
    product_id = str(product_id)

    if product_id in cart:
        del cart[product_id]

    request.session['cart'] = cart

    return redirect('cart')



# Update Cart Quantity
def update_cart(request, product_id):

    if request.method == 'POST':

        cart = request.session.get('cart', {})
        product_id = str(product_id)

        action = request.POST.get('action')

        if product_id in cart:

            product = get_object_or_404(Product, id=product_id)

            quantity = int(cart[product_id]['quantity'])

            if action == 'increase':

                if quantity < product.stock:
                    cart[product_id]['quantity'] = quantity + 1
                    messages.success(request, 'Quantity increased.')
                else:
                    messages.warning(request, 'Available stock limit reached.')

            elif action == 'decrease':

                if quantity > 1:
                    cart[product_id]['quantity'] = quantity - 1
                    messages.success(request, 'Quantity decreased.')

            request.session['cart'] = cart
            request.session.modified = True

    return redirect('cart')


# Checkout Page
@login_required(login_url='login')
def checkout(request):
    cart_items = request.session.get('cart', {})

    if not cart_items:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart')

    total = Decimal('0.00')

    for item in cart_items.values():
        total += Decimal(str(item['price'])) * int(item['quantity'])

    return render(request, 'store/checkout.html', {
        'cart_items': cart_items,
        'total': total
    })



# Place Order
@login_required(login_url='login')
@transaction.atomic
def place_order(request):

    if request.method == 'POST':

        cart_items = request.session.get('cart', {})

        if not cart_items:
            messages.error(request, 'Your cart is empty.')
            return redirect('cart')

        customer_name = request.POST.get('customer_name')
        phone = request.POST.get('phone')
        address = request.POST.get('address')

        if not customer_name or not phone or not address:
            messages.error(request, 'Please fill in all checkout details.')
            return redirect('checkout')

        total_amount = Decimal('0.00')
        order_products = []

        # Lock products and check stock
        for product_id, item in cart_items.items():

            product = get_object_or_404(
                Product.objects.select_for_update(),
                id=product_id
            )

            quantity = int(item['quantity'])

            if quantity <= 0 or product.stock < quantity:
                messages.error(
                    request,
                    f'Insufficient stock for {product.name}.'
                )
                return redirect('cart')

            discounted_price = product.get_discounted_price()
            total_amount += discounted_price * quantity

            order_products.append((product, quantity))

        # Create Order
        order = Order.objects.create(
            user=request.user,
            customer_name=customer_name,
            phone=phone,
            address=address,
            total_amount=total_amount
        )

        # Create Order Items and update stock
        for product, quantity in order_products:

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                original_price=product.price,
                discount_percentage=product.discount_percentage,
                price=product.get_discounted_price()
        )
            product.stock -= quantity
            product.save(update_fields=['stock'])

        # Clear Cart
        request.session['cart'] = {}
        request.session.modified = True

        return render(request, 'store/order_success.html', {
            'order': order
        })

    return redirect('checkout')


# Order History
@login_required(login_url='login')
def order_history(request):
    orders = Order.objects.filter(
        user=request.user
    ).order_by('-order_date')

    return render(request, 'store/order_history.html', {
        'orders': orders
    })


# Category List
def category_list(request):
    categories = Category.objects.all()

    return render(request, 'store/categories.html', {
        'categories': categories
    })


# Products by Category

def category_products(request, category_id):

    category = get_object_or_404(Category, id=category_id)

    products = Product.objects.filter(
        category=category,
        available=True
    ).annotate(
        average_rating=Avg('reviews__rating'),
        total_reviews=Count('reviews')
    )

    return render(request, 'store/category_products.html', {
        'category': category,
        'products': products
    })


# Add Product to Wishlist
def add_to_wishlist(request, product_id):
    get_object_or_404(Product, id=product_id)

    wishlist_ids = request.session.get('wishlist', [])

    if product_id not in wishlist_ids:
        wishlist_ids.append(product_id)
        request.session['wishlist'] = wishlist_ids
        messages.success(request, 'Product added to wishlist!')
    else:
        messages.info(request, 'Product is already in your wishlist.')

    return redirect('wishlist')


# Wishlist Page
def wishlist(request):
    wishlist_ids = request.session.get('wishlist', [])

    products = Product.objects.filter(id__in=wishlist_ids)

    return render(request, 'store/wishlist.html', {
        'products': products
    })


# Remove Product from Wishlist
def remove_from_wishlist(request, product_id):
    if request.method == 'POST':
        wishlist_ids = request.session.get('wishlist', [])

        if product_id in wishlist_ids:
            wishlist_ids.remove(product_id)
            request.session['wishlist'] = wishlist_ids
            messages.success(request, 'Product removed from wishlist.')

    return redirect('wishlist')


# Customer Registration
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            messages.success(request, 'Registration successful!')
            return redirect('home')
    else:
        form = UserCreationForm()

    return render(request, 'store/register.html', {
        'form': form
    })


# Customer Login
def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, 'Login successful!')
            return redirect('home')
    else:
        form = AuthenticationForm()

    return render(request, 'store/login.html', {
        'form': form
    })


# Customer Logout
def user_logout(request):
    if request.method == 'POST':
        auth_logout(request)
        messages.success(request, 'You have logged out successfully.')

    return redirect('home')


# Customer Profile and Edit Profile
@login_required(login_url='login')
def profile(request):
    if request.method == 'POST':
        request.user.first_name = request.POST.get('first_name', '')
        request.user.last_name = request.POST.get('last_name', '')
        request.user.email = request.POST.get('email', '')

        request.user.save()

        messages.success(request, 'Profile updated successfully!')

        return redirect('profile')

    return render(request, 'store/profile.html', {
        'customer': request.user
    })


# Change Password
@login_required(login_url='login')
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)

        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)

            messages.success(
                request,
                'Your password has been changed successfully!'
            )

            return redirect('profile')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'store/change_password.html', {
        'form': form
    })


# Forgot Password
def forgot_password(request):
    if request.method == 'POST':
        form = PasswordResetForm(request.POST)

        if form.is_valid():
            form.save(
                request=request,
                use_https=request.is_secure(),
                email_template_name='store/password_reset_email.html',
                subject_template_name='store/password_reset_subject.txt'
            )

            messages.success(
                request,
                'If an account exists for that email, reset instructions have been generated.'
            )

            return redirect('login')
    else:
        form = PasswordResetForm()

    return render(request, 'store/forgot_password.html', {
        'form': form
    })



# Contact Us Page
def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        subject = request.POST.get('subject')
        message = request.POST.get('message')

        if name and email and subject and message:
            ContactMessage.objects.create(
                name=name,
                email=email,
                subject=subject,
                message=message
            )

            messages.success(
                request,
                'Thank you! Your message has been submitted successfully.'
            )

            return redirect('contact')

        messages.error(request, 'Please fill in all fields.')

    return render(request, 'store/contact.html')



@login_required(login_url='login')
def add_review(request, product_id):

    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':

        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '').strip()

        existing_review = Review.objects.filter(
            user=request.user,
            product=product
        ).exists()

        if existing_review:
            messages.error(
                request,
                'You have already reviewed this product.'
            )

        elif not rating or not comment:
            messages.error(
                request,
                'Please fill in all fields.'
            )

        elif not rating.isdigit() or int(rating) not in range(1, 6):
            messages.error(
                request,
                'Please select a rating between 1 and 5.'
            )

        else:

            Review.objects.create(
                user=request.user,
                product=product,
                rating=int(rating),
                comment=comment
            )

            messages.success(
                request,
                'Your review has been submitted successfully!'
            )

    return redirect('product_detail', product_id=product.id)

@login_required(login_url='login')
def edit_review(request, review_id):

    review = get_object_or_404(
        Review,
        id=review_id,
        user=request.user
    )

    if request.method == 'POST':

        rating = request.POST.get('rating')
        comment = request.POST.get('comment')

        if not rating or not comment.strip():
            messages.error(request, 'Please fill in all fields.')

        elif not rating.isdigit() or int(rating) not in range(1, 6):
            messages.error(request, 'Rating must be between 1 and 5.')

        else:
            review.rating = int(rating)
            review.comment = comment.strip()
            review.save()

            messages.success(request, 'Review updated successfully!')

            return redirect(
                'product_detail',
                product_id=review.product.id
            )

    return render(request, 'store/edit_review.html', {
        'review': review
    })

@login_required(login_url='login')
def delete_review(request, review_id):

    review = get_object_or_404(
        Review,
        id=review_id,
        user=request.user
    )

    product_id = review.product.id

    if request.method == 'POST':
        review.delete()
        messages.success(request, 'Review deleted successfully!')

    return redirect('product_detail', product_id=product_id)


@login_required(login_url='login')
def cancel_order(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    if request.method == 'POST':

        if order.status == 'Pending':
            order.status = 'Cancelled'
            order.save()

            messages.success(
                request,
                'Your order has been cancelled successfully!'
            )

        else:
            messages.error(
                request,
                'Only pending orders can be cancelled.'
            )

    return redirect('order_history')


@login_required(login_url='login')
def download_invoice(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="ShopEase_Invoice_{order.id}.pdf"'
    )

    pdf = canvas.Canvas(response)
    pdf.setTitle(f"ShopEase Invoice - Order {order.id}")

    y = 800

    # Heading
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(50, y, "ShopEase - Order Invoice")

    y -= 40
    pdf.setFont("Helvetica", 11)

    # Customer details
    pdf.drawString(50, y, f"Order ID: #{order.id}")
    y -= 20

    pdf.drawString(
        50, y,
        f"Order Date: {order.order_date.strftime('%d %b %Y, %I:%M %p')}"
    )
    y -= 20

    pdf.drawString(50, y, f"Customer: {order.customer_name}")
    y -= 20

    pdf.drawString(50, y, f"Phone: {order.phone}")
    y -= 20

    pdf.drawString(50, y, f"Address: {order.address[:90]}")
    y -= 35

    # Product table headings
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, y, "Product")
    pdf.drawString(300, y, "Qty")
    pdf.drawString(360, y, "Price")
    pdf.drawString(450, y, "Subtotal")

    y -= 20
    pdf.setFont("Helvetica", 10)

    # Order items
    for item in order.items.select_related('product').all():

        if y < 80:
            pdf.showPage()
            y = 800
            pdf.setFont("Helvetica", 10)

        product_name = item.product.name[:35]
        subtotal = item.price * item.quantity

        pdf.drawString(50, y, product_name)
        pdf.drawString(300, y, str(item.quantity))
        pdf.drawString(360, y, f"Rs. {item.price}")
        pdf.drawString(450, y, f"Rs. {subtotal}")

        y -= 20

    # Total and status
    y -= 15
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(
        50, y,
        f"Total Amount: Rs. {order.total_amount}"
    )

    y -= 25
    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y, f"Order Status: {order.status}")

    y -= 40
    pdf.drawString(
        50, y,
        "Thank you for shopping with ShopEase!"
    )

    pdf.save()

    return response
