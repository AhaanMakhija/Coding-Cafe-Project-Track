"""Saving uploaded files to disk safely.

Kept separate from the routes so the forum can reuse it for attachments, and
so the rules (allowed types, random names) are tested in one place.
"""

import os
import uuid

# Only document and image types. Anything that could run in a browser or on the
# server (.html, .svg, .exe, .py, ...) is refused.
ALLOWED_EXTENSIONS = {"pdf", "docx", "pptx", "png", "jpg", "jpeg"}


def file_extension(filename):
    """Lower-case extension without the dot: "Notes.PDF" -> "pdf", "notes" -> "".

    Splits on the last dot by hand: os.path.splitext(".pdf") says a name that
    starts with a dot has no extension, while the form's FileAllowed check says
    it is a PDF. The two disagreeing let ".pdf" pass the form and then crash here.
    """
    name = os.path.basename((filename or "").replace("\\", "/"))
    return name.rsplit(".", 1)[1].lower() if "." in name else ""


def is_allowed_file(filename):
    return file_extension(filename) in ALLOWED_EXTENSIONS


def is_empty_file(file_storage):
    """True if an upload has no bytes (e.g. a 0 KB file or a cancelled download)."""
    stream = file_storage.stream
    position = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(position)  # put the stream back so the file can still be saved
    return size == 0


def save_upload(file_storage, upload_folder):
    """Save an uploaded file under a new random name and return that name.

    The user's filename is never used as the path: names like "../../app.py"
    could escape the uploads folder, and two people uploading "notes.pdf" would
    overwrite each other. A random UUID avoids both.

    Raises:
        ValueError: if the file type is not allowed.
    """
    # Only the extension of the user's filename is kept, and only if it is on the
    # allow-list, so the rest of the name can never reach the disk.
    extension = file_extension(file_storage.filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(f"File type not allowed: {file_storage.filename!r}")

    stored_name = f"{uuid.uuid4().hex}.{extension}"
    os.makedirs(upload_folder, exist_ok=True)
    file_storage.save(os.path.join(upload_folder, stored_name))
    return stored_name


def delete_upload(stored_name, upload_folder):
    """Remove a stored file if it exists (used when saving to the database fails)."""
    path = os.path.join(upload_folder, stored_name)
    if os.path.isfile(path):
        os.remove(path)
