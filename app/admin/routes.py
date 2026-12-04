"""Routes for the admin pages. All URLs here start with /admin."""

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user
from sqlalchemy import func, or_

from app.admin import bp
from app.admin.forms import EditUserForm
from app.auth.decorators import admin_required
from app.extensions import db
from app.models import ROLES, Event, Post, Thread, User


def activity(user):
    """How much each account has done, for the details page."""
    def count(model, column):
        return db.session.scalar(db.select(func.count()).select_from(model).where(column == user.id))
    return {
        "Resources added": len(user.resources),
        "Threads started": count(Thread, Thread.author_id),
        "Replies posted": count(Post, Post.author_id),
        "Events added": count(Event, Event.creator_id),
        "Weekly classes": len(user.class_slots),
    }


@bp.route("/")
@admin_required
def users():
    """Every account, with search by name or email and a role filter."""
    q = (request.args.get("q") or "").strip()[:100]
    role = request.args.get("role", "")
    query = db.select(User)
    if q:
        query = query.where(or_(User.name.icontains(q, autoescape=True),
                                User.email.icontains(q, autoescape=True)))
    if role in ROLES:
        query = query.filter_by(role=role)
    accounts = db.session.scalars(query.order_by(User.role, User.name)).all()
    totals = dict(db.session.execute(db.select(User.role, func.count()).group_by(User.role)).all())
    return render_template("admin/users.html", accounts=accounts, q=q, role=role,
                           roles=ROLES, totals=totals)


@bp.route("/users/<int:user_id>", methods=["GET", "POST"])
@admin_required
def user_detail(user_id):
    user = db.get_or_404(User, user_id)
    form = EditUserForm(user=user, data={"name": user.name, "email": user.email, "role": user.role,
                                         "email_verified": user.is_verified})

    if form.validate_on_submit():
        changes = []
        if form.name.data != user.name:
            user.name = form.name.data
            changes.append("name")
        if form.email.data.lower() != user.email:
            user.email = form.email.data  # the model lower-cases it
            changes.append("email")
        if form.role.data != user.role:
            user.role = form.role.data
            changes.append(f"role (now {user.role})")
        if form.email_verified.data != user.is_verified:
            # e.g. someone whose university blocks the email: an admin can vouch for them.
            if form.email_verified.data:
                user.mark_verified()
            else:
                user.email_verified_at = None
            changes.append("email verified" if user.is_verified else "email unverified")
        if form.new_password.data:
            user.set_password(form.new_password.data)  # also logs them out everywhere
            user.clear_failed_logins()
            changes.append("password")
        elif form.unlock.data and user.lock_minutes_left():
            user.clear_failed_logins()
            changes.append("unlocked")
        db.session.commit()
        if form.new_password.data and user.id == current_user.id:
            # A new password logs the account out everywhere; keep this browser logged in,
            # like Settings → Change password does.
            login_user(user)

        flash(f"Updated {user.name}: {', '.join(changes)}." if changes else "Nothing changed.",
              "success" if changes else "info")
        return redirect(url_for("admin.user_detail", user_id=user.id))

    return render_template("admin/user_detail.html", user=user, form=form, activity=activity(user))
