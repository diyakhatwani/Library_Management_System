import os
import mysql.connector
from mysql.connector import Error

DUE_DAYS = 14      # days allowed to return a book
FINE_PER_DAY = 2   # late fine in rupees per day


def connect_db():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="library_management",
            port=3306
        )
        if connection.is_connected():
            print("Database Connected Successfully!")
            return connection
    except Error as e:
        print("Database Connection Failed:", e)
    return None


def ask_number(message):
    while True:
        value = input(message).strip()
        if value.isdecimal():
            return int(value)
        print("Please enter numbers only.")


def color(text, code):
    return f"\033[{code}m{text}\033[0m"


def ok(text):
    print(color(text, 92))


def bad(text):
    print(color(text, 91))


def show(cur, query, values=()):
    cur.execute(query, values)
    rows = [["-" if v is None else str(v) for v in row] for row in cur.fetchall()]
    if not rows:
        bad("No records found.")
        return
    heads = list(cur.column_names)
    widths = [max(len(x) for x in column) for column in zip(heads, *rows)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt(row):
        return "| " + " | ".join(v.ljust(w) for v, w in zip(row, widths)) + " |"

    print(line, color(fmt(heads), 96), line, sep="\n")
    for row in rows:
        print(fmt(row))
    print(line)
    print(f"Total: {len(rows)}")

def add_book(db, cur):
    title = input("Title: ").strip()
    author = input("Author: ").strip()
    if not title or not author:
        print("Title and author are required.")
        return
    category = input("Category: ").strip()
    quantity = ask_number("Quantity: ")
    cur.execute("INSERT INTO books (title, author, category, quantity) VALUES (%s, %s, %s, %s)",
                (title, author, category, quantity))
    db.commit()
    ok("Book added successfully.")


def view_books(db, cur):
    show(cur, "SELECT * FROM books")


def search_book(db, cur):
    text = input("Title, author or category: ").strip()
    key = f"%{text.replace(' ', '')}%"
    show(cur, """SELECT * FROM books
                 WHERE REPLACE(title, ' ', '') LIKE %s
                    OR REPLACE(author, ' ', '') LIKE %s
                    OR REPLACE(category, ' ', '') LIKE %s""", (key, key, key))


def delete_book(db, cur):
    book_id = ask_number("Book ID: ")
    try:
        cur.execute("DELETE FROM books WHERE book_id=%s", (book_id,))
        db.commit()
        print("Book deleted." if cur.rowcount else "Book not found.")
    except mysql.connector.IntegrityError:
        db.rollback()
        print("This book has issue records and cannot be deleted.")


def add_member(db, cur):
    name = input("Name: ").strip()
    if not name:
        print("Name is required.")
        return
    phone = input("Phone: ").strip()
    email = input("Email: ").strip()
    cur.execute("INSERT INTO members (name, phone, email) VALUES (%s, %s, %s)",
                (name, phone, email))
    db.commit()
    ok(f"Member added. ID: {cur.lastrowid}")


def view_members(db, cur):
    show(cur, "SELECT * FROM members")


def issue_book(db, cur):
    book_id = ask_number("Book ID: ")
    member_id = ask_number("Member ID: ")
    cur.execute("SELECT member_id FROM members WHERE member_id=%s", (member_id,))
    if not cur.fetchall():
        print("Member not found.")
        return
    cur.execute("UPDATE books SET quantity = quantity - 1 WHERE book_id=%s AND quantity > 0",
                (book_id,))
    if not cur.rowcount:
        db.rollback()
        print("Book not found or out of stock.")
        return
    cur.execute("INSERT INTO issued_books (book_id, member_id, issue_date) VALUES (%s, %s, CURDATE())",
                (book_id, member_id))
    db.commit()
    ok(f"Book issued. Issue ID: {cur.lastrowid}. {DUE_DAYS} days are allowed for return.")


def return_book(db, cur):
    issue_id = ask_number("Issue ID: ")
    cur.execute("SELECT book_id, DATEDIFF(CURDATE(), issue_date) FROM issued_books WHERE issue_id=%s AND return_date IS NULL",
                (issue_id,))
    rows = cur.fetchall()
    if not rows:
        print("Issue record not found or book already returned.")
        return
    cur.execute("UPDATE issued_books SET return_date = CURDATE() WHERE issue_id=%s", (issue_id,))
    cur.execute("UPDATE books SET quantity = quantity + 1 WHERE book_id=%s", (rows[0][0],))
    db.commit()
    ok("Book returned.")
    late = rows[0][1] - DUE_DAYS
    if late > 0:
        bad(f"{late} days late. Fine: Rs {late * FINE_PER_DAY}")


def view_issued(db, cur):
    show(cur, """SELECT i.issue_id, b.title, m.name, i.issue_date, i.return_date
                 FROM issued_books i
                 JOIN books b ON i.book_id = b.book_id
                 JOIN members m ON i.member_id = m.member_id""")


def update_book(db, cur):
    book_id = ask_number("Book ID: ")
    cur.execute("SELECT title, quantity FROM books WHERE book_id=%s", (book_id,))
    rows = cur.fetchall()
    if not rows:
        bad("Book not found.")
        return
    print(f"{rows[0][0]} - current stock: {rows[0][1]}")
    quantity = ask_number("New quantity: ")
    cur.execute("UPDATE books SET quantity=%s WHERE book_id=%s", (quantity, book_id))
    db.commit()
    ok("Stock updated.")


def overdue(db, cur):
    show(cur, """SELECT i.issue_id, b.title, m.name, m.phone,
                        DATEDIFF(CURDATE(), i.issue_date) - %s AS late_days,
                        (DATEDIFF(CURDATE(), i.issue_date) - %s) * %s AS fine
                 FROM issued_books i
                 JOIN books b ON i.book_id = b.book_id
                 JOIN members m ON i.member_id = m.member_id
                 WHERE i.return_date IS NULL AND DATEDIFF(CURDATE(), i.issue_date) > %s""",
         (DUE_DAYS, DUE_DAYS, FINE_PER_DAY, DUE_DAYS))


def summary(db, cur):
    show(cur, """SELECT (SELECT COUNT(*) FROM books) AS titles,
                        (SELECT COALESCE(SUM(quantity), 0) FROM books) AS in_stock,
                        (SELECT COUNT(*) FROM members) AS members,
                        (SELECT COUNT(*) FROM issued_books WHERE return_date IS NULL) AS issued""")


def main():
    os.system("cls" if os.name == "nt" else "clear")
    db = connect_db()
    if db is None:
        return
    cur = db.cursor()
    menu = [("Add Book", add_book), ("View Books", view_books),
            ("Search Book", search_book), ("Update Stock", update_book),
            ("Delete Book", delete_book), ("Add Member", add_member),
            ("View Members", view_members), ("Issue Book", issue_book),
            ("Return Book", return_book), ("Issued History", view_issued),
            ("Late Books + Fine", overdue), ("Summary", summary)]
    while True:
        print(color("\n========== LIBRARY MANAGEMENT ==========", 93))
        for number, (label, _) in enumerate(menu, 1):
            print(f" {number:>2}. {label:<18}", end="\n" if number % 2 == 0 else "")
        print("  0. Exit")
        choice = ask_number("Choice: ")
        if choice == 0:
            ok("Thank you!")
            break
        if choice > len(menu):
            bad("Invalid choice.")
            continue
        label, work = menu[choice - 1]
        print(color(f"\n--- {label} ---", 96))
        try:
            work(db, cur)
            db.commit()
        except Error as e:
            db.rollback()
            bad(f"Error: {e}")
        input("\nPress Enter to continue...")
    cur.close()
    db.close()


if __name__ == "__main__":
    main()
