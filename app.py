import pandas as pd
import os
import os
import sys
from fpdf import FPDF
from flask import Flask, render_template, request, redirect, session, send_file,flash
from datetime import datetime
import io
import pdfkit
import sqlite3
from reportlab.pdfgen import canvas
from datetime import datetime
from fpdf import FPDF
import random
base_path = getattr(sys, '_MEIPASS', os.path.abspath("."))
app = Flask(
    __name__,
    template_folder=os.path.join(base_path, "templates"),
    static_folder=os.path.join(base_path, "static")
)

app.secret_key = "my_secret_key_123"
# -----------------------
# CREATE FILES
# -----------------------

if not os.path.exists("users.csv"):
    pd.DataFrame(columns=["id","name","email","password","account","balance","status"]).to_csv("users.csv",index=False)

if not os.path.exists("transactions.csv"):
    pd.DataFrame(columns=["user","type","amount","from_account","to_account","date"]).to_csv("transactions.csv",index=False)

# -----------------------
# ACCOUNT NUMBER
# -----------------------
def generate_account():
    users = pd.read_csv("users.csv")

    if users.empty:
        return "100000000001"

    # ✅ MAX account number घे
    max_account = users["account"].astype(int).max()

    new_account = str(max_account + 1)

    return new_account
# -----------------------
# HOME
# -----------------------

@app.route("/")
@app.route("/")
def home():
    logout_flag = session.pop("logout_flag", False)
    return render_template("home.html", logout_flag=logout_flag)

# -----------------------
# LOGIN
# -----------------------
@app.route("/login", methods=["GET","POST"])
def login():

    error=None

    if request.method=="POST":

        email=request.form["email"]
        password=request.form["password"]

        if email == "admin@bank.com" and password == "admin123":
            session["admin"] = True
            return redirect("/admin")

        users=pd.read_csv("users.csv")

        user=users[(users.email==email) & (users.password.astype(str)==password)]

        if not user.empty:

            if user.iloc[0]["status"]=="frozen":
                error="Account Frozen"

            else:
                session["user"]=email
                session["welcome_flag"] = True
                return redirect("/dashboard")

        else:
            error="Invalid login"

    return render_template("login.html",error=error)

# -----------------------
# REGISTER
# -----------------------

@app.route("/register",methods=["GET","POST"])
def register():

    if request.method == "POST":

        name=request.form["name"]
        email=request.form["email"]
        password=request.form["password"]

        users=pd.read_csv("users.csv")

        account=generate_account()

        new_user={
        "id":len(users)+1,
        "name":name,
        "email":email,
        "password":password,
        "account":account,
        "balance":500,
        "status":"active"
        }

        users=pd.concat([users,pd.DataFrame([new_user])],ignore_index=True)
        users.to_csv("users.csv",index=False)

        return redirect("/login")

    return render_template("register.html")

# -----------------------
# DASHBOARD
# -----------------------

@app.route("/dashboard")
def dashboard():

    if "user" not in session:
        return redirect("/login")

    users=pd.read_csv("users.csv")
    user=users[users.email==session["user"]].iloc[0]

    welcome_flag = session.pop("welcome_flag", False)

    deposit_flag = session.pop("deposit_flag", False)
    withdraw_flag = session.pop("withdraw_flag", False)
    transfer_flag = session.pop("transfer_flag", False)

    deposit_msg = session.pop("deposit_msg", "")
    withdraw_msg = session.pop("withdraw_msg", "")
    transfer_msg = session.pop("transfer_msg", "")

    error_msg = session.pop("error_msg", "")

    return render_template("dashboard.html",
                           user=user,
                           welcome_flag=welcome_flag,
                           deposit_flag=deposit_flag,
                           withdraw_flag=withdraw_flag,
                           transfer_flag=transfer_flag,
                           deposit_msg=deposit_msg,
                           withdraw_msg=withdraw_msg,
                           transfer_msg=transfer_msg,
                           error_msg=error_msg)

# -----------------------
# DEPOSIT
# -----------------------

@app.route("/deposit", methods=["GET","POST"])
def deposit():

    if "user" not in session:
        return redirect("/login")

    if request.method=="POST":

        amount=float(request.form["amount"])

        users=pd.read_csv("users.csv")

        users.loc[users.email==session["user"],"balance"] += amount

        users.to_csv("users.csv",index=False)

        trans=pd.read_csv("transactions.csv")

        new={
        "user":session["user"],
        "type":"Deposit",
        "amount":amount,
        "from_account":"-",
        "to_account":"-",
        "date":datetime.now()
        }

        trans=pd.concat([trans,pd.DataFrame([new])],ignore_index=True)
        trans.to_csv("transactions.csv",index=False)
        # ADD THIS BEFORE redirect
        session["deposit_flag"] = True
        session["deposit_msg"] = f"₹{amount} deposited successfully"

        return redirect("/dashboard")

        return redirect("/dashboard")

    return render_template("deposit.html")

# -----------------------
# WITHDRAW
# -----------------------

@app.route("/withdraw", methods=["GET","POST"])
def withdraw():

    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":

        try:
            amount = float(request.form["amount"])

            # ❌ Invalid amount check
            if amount <= 0:
                flash("Enter valid amount ❌")
                return redirect("/withdraw")

            users = pd.read_csv("users.csv")

            user_row = users.loc[users.email == session["user"]]

            # ❌ User not found (extra safety)
            if user_row.empty:
                flash("User not found ❌")
                return redirect("/logout")

            balance = float(user_row["balance"].values[0])

            # ❌ Insufficient balance
            if amount > balance:
                flash("Insufficient Balance ❌")
                return redirect("/withdraw")

            # ✅ Deduct balance
            users.loc[users.email == session["user"], "balance"] = balance - amount
            users.to_csv("users.csv", index=False)

            # ✅ Save transaction safely
            try:
                trans = pd.read_csv("transactions.csv")
            except:
                trans = pd.DataFrame(columns=[
                    "user","type","amount","from_account","to_account","date"
                ])

            new = {
                "user": session["user"],
                "type": "Withdraw",
                "amount": amount,
                "from_account": "-",
                "to_account": "-",
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            trans = pd.concat([trans, pd.DataFrame([new])], ignore_index=True)
            trans.to_csv("transactions.csv", index=False)

            flash("Withdrawal Successful ✅")
            return redirect("/dashboard")

        except:
            flash("Something went wrong ❌")
            return redirect("/withdraw")

    return render_template("withdraw.html")

# -----------------------
# TRANSFER
# -----------------------
@app.route("/transfer", methods=["GET","POST"])
def transfer():

    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":

        try:
            to_account = request.form["account"]
            amount = float(request.form["amount"])

            users = pd.read_csv("users.csv")

            sender = users[users.email == session["user"]]

            # ✅ FIRST check sender exists
            if sender.empty:
                flash("User not found ❌")
                return redirect("/login")

            # ✅ define sender_account FIRST
            sender_account = str(sender.iloc[0]["account"])  # or account_number (same everywhere use kar!)

            # 🔴 NOW self transfer check
            if str(to_account) == sender_account:
                flash("Cannot transfer to your own account ❌")
                return redirect("/dashboard")

            # ❌ User safety
            if sender.empty:
                flash("User not found ❌")
                return redirect("/login")

            balance = float(sender.iloc[0]["balance"])
            sender_account = sender.iloc[0]["account"]

            # ❌ Invalid amount
            if amount <= 0:
                flash("Enter valid amount ❌")
                return redirect("/dashboard")

            # ❌ Insufficient balance
            if amount > balance:
                flash("Insufficient Balance ❌")
                return redirect("/dashboard")


            # ❌ Receiver check
            receiver = users[users.account.astype(str) == str(to_account)]

            if receiver.empty:
                flash("Invalid Account Number ❌")
                return redirect("/dashboard")

            receiver_name = receiver.iloc[0]["name"]

            # ✅ Balance update
            users.loc[users.email == session["user"], "balance"] = balance - amount
            users.loc[users.account.astype(str)==str(to_account),"balance"] += amount

            users.to_csv("users.csv", index=False)

            # ✅ Transaction save
            try:
                trans = pd.read_csv("transactions.csv")
            except:
                trans = pd.DataFrame(columns=[
                    "user","type","amount","from_account","to_account","date"
                ])

            new = {
                "user": session["user"],
                "type": "Transfer",
                "amount": amount,
                "from_account": sender_account,
                "to_account": to_account,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            trans = pd.concat([trans, pd.DataFrame([new])], ignore_index=True)
            trans.to_csv("transactions.csv", index=False)

            # ✅ SUCCESS POPUP MESSAGE
            flash(f"₹{amount} transferred successfully to {receiver_name} ✅")

            return redirect("/dashboard")

        except:
            flash("Something went wrong ❌")
            return redirect("/dashboard")

    return render_template("transfer.html")

@app.route("/get_name")
def get_name():
    acc = request.args.get("account")

    users = pd.read_csv("users.csv")

    user = users[users.account.astype(str) == str(acc)]

    if user.empty:
        return {"name": "Not Found"}

    return {"name": user.iloc[0]["name"]}
# -----------------------
# HISTORY
# -----------------------

@app.route("/history")
def history():

    if "user" not in session:
        return redirect("/login")

    trans = pd.read_csv("transactions.csv")
    email = session["user"]
    data = trans[trans["user"] == email]

    # ✅ NEW CODE (add only this)
    users = pd.read_csv("users.csv")
    user_data = users[users["email"] == email].iloc[0]

    return render_template("history.html", data=data, user=user_data)

@app.route("/download_statement")
@app.route("/download_statement")
def download_statement():

    if "user" not in session:
        return redirect("/login")

    email = session["user"]

    trans = pd.read_csv("transactions.csv")
    users = pd.read_csv("users.csv")

    # ✅ SAME FILTER
    data = trans[trans["user"] == email]

    # ✅ SORT
    data = data.sort_values(by="date", ascending=False)

    # ✅ USER DATA (IMPORTANT)
    user = users[users["email"] == email].iloc[0]

    total_deposit = data[data["type"] == "Deposit"]["amount"].sum()
    total_withdraw = data[data["type"] == "Withdraw"]["amount"].sum()
    total_transfer = data[data["type"] == "Transfer"]["amount"].sum()

    # ✅ FIXED BALANCE (MATCH WITH UI)
    closing_balance = user["balance"]

    pdf = FPDF()
    pdf.add_page()

    # LOGO
    pdf.image("static/images/logo.jpg",10,8,25)

    # TITLE
    pdf.set_font("Arial","B",18)
    pdf.cell(0,10,"YOUR BANK",0,1,"C")

    pdf.set_font("Arial","",14)
    pdf.cell(0,6,"Official Bank Report",0,1,"C")

    pdf.ln(7)

    # DATE
    date = datetime.now().strftime("%d-%m-%Y %H:%M")
    pdf.set_font("Arial","",10)
    pdf.cell(0,6,f"Date : {date}",0,1)

    pdf.ln(4)

    # ✅ USER DETAILS (FIXED)
    pdf.set_font("Arial","B",10)
    pdf.cell(0,6,f"Name : {user['name']}",0,1)
    pdf.cell(0,6,f"Account Number : {user['account']}",0,1)
    pdf.cell(0,6,f"Email : {user['email']}",0,1)

    pdf.ln(4)

    # SUMMARY
    pdf.cell(0,6,f"Total Customers : 1",0,1)
    pdf.cell(0,6,f"Total Balance : Rs {closing_balance}",0,1)
    pdf.cell(0,6,f"Total Deposits : Rs {total_deposit}",0,1)
    pdf.cell(0,6,f"Total Withdrawals : Rs {total_withdraw}",0,1)
    pdf.cell(0,6,f"Total Transfers : Rs {total_transfer}",0,1)

    pdf.ln(8)

    # TABLE TITLE
    pdf.set_font("Arial","B",11)
    pdf.cell(0,6,"Recent Transactions",0,1)

    pdf.ln(3)

    # HEADER
    pdf.set_font("Arial","B",10)

    pdf.cell(40,8,"User",1)
    pdf.cell(35,8,"Type",1)
    pdf.cell(30,8,"Amount",1)
    pdf.cell(40,8,"From",1)
    pdf.cell(30,8,"To",1)

    pdf.ln()

    pdf.set_font("Arial","",10)

    # LOOP
    for row in data.itertuples():

        pdf.cell(40,8,str(row.user),1)
        pdf.cell(35,8,str(row.type),1)
        pdf.cell(30,8,"Rs "+str(row.amount),1)
        pdf.cell(40,8,str(row.from_account),1)
        pdf.cell(30,8,str(row.to_account),1)

        pdf.ln()

    pdf.ln(10)

    # FINAL BALANCE
    pdf.set_font("Arial","B",12)
    pdf.cell(0,8,f"Closing Balance : Rs {closing_balance}",0,1)

    pdf.ln(10)

    pdf.set_font("Arial", "", 10)

    pdf.cell(0, 6, "---------------------------------------------------------------", 0, 1, "C")
    pdf.ln(3)

    pdf.cell(0, 6, "This is a computer generated report.", 0, 1, "C")
    pdf.cell(0, 6, "Thank You For Visiting YOUR BANK.", 0, 1, "C")

    pdf.ln(5)

    pdf.cell(0, 6, "Contact Us", 0, 1, "C")
    pdf.cell(0, 6, "Customer Care : 1800-123-456", 0, 1, "C")
    pdf.cell(0, 6, "Email : support@yourbank.com", 0, 1, "C")
    pdf.cell(0, 6, "Branch : Parbhani, Maharashtra", 0, 1, "C")

    pdf.ln(10)

    pdf.cell(0, 6, "Authorized Signature", 0, 1, "R")

    pdf.output("bank_statement.pdf")

    return send_file("bank_statement.pdf", as_attachment=True)
# -----------------------
# ADMIN DASHBOARD
# -----------------------

@app.route('/admin')
def admin_dashboard():

    users = pd.read_csv("users.csv")
    transactions = pd.read_csv("transactions.csv")

    total_customers = len(users)
    total_balance = users["balance"].sum()
    total_transactions = len(transactions)
    frozen_accounts = len(users[users["status"]=="frozen"])

    return render_template(
        "admin.html",
        total_customers=total_customers,
        total_balance=total_balance,
        total_transactions=total_transactions,
        frozen_accounts=frozen_accounts
    )
# -----------------------
# CUSTOMER MANAGEMENT
# -----------------------

@app.route("/admin/customers")
def admin_customers():

    if "admin" not in session:
        return redirect("/login")

    users = pd.read_csv("users.csv")

    return render_template("admin_customers.html", users=users)

# -----------------------
# ADMIN USER HISTORY
# -----------------------

@app.route("/admin/user/<email>")
def admin_user_history(email):

    if "admin" not in session:
        return redirect("/login")

    trans = pd.read_csv("transactions.csv")
    users = pd.read_csv("users.csv")

    # ✅ transactions
    data = trans[trans["user"] == email]

    # ✅ user details
    user = users[users["email"] == email].iloc[0]

    # ✅ optional sort (better UI)
    data = data.sort_values(by="date", ascending=False)

    return render_template("admin_history.html",
                           data=data,
                           user=user)

# -----------------------
# FREEZE USER
# -----------------------

@app.route("/admin/freeze/<email>")
def freeze_user(email):

    users=pd.read_csv("users.csv")

    users.loc[users.email==email,"status"]="frozen"

    users.to_csv("users.csv",index=False)

    return redirect("/admin/customers")

# -----------------------
# UNFREEZE USER
# -----------------------

@app.route("/admin/unfreeze/<email>")
def unfreeze_user(email):

    users = pd.read_csv("users.csv")

    users.loc[users.email == email, "status"] = "active"

    users.to_csv("users.csv", index=False)

    return redirect("/admin/customers")

# -----------------------
# DELETE USER
# -----------------------

@app.route("/admin/delete/<email>")
def delete_user(email):

    users=pd.read_csv("users.csv")

    users=users[users.email!=email]

    users.to_csv("users.csv",index=False)

    return redirect("/admin/customers")

# -----------------------
# ADJUST BALANCE
# -----------------------

@app.route("/admin/adjust/<email>", methods=["GET","POST"])
def adjust_user(email):

    if "admin" not in session:
        return redirect("/login")

    users = pd.read_csv("users.csv")

    if request.method == "POST":

        amount = float(request.form["amount"])
        action = request.form["action"]   # add / subtract

        if action == "add":
            users.loc[users.email == email, "balance"] += amount
        else:
            users.loc[users.email == email, "balance"] -= amount

        users.to_csv("users.csv", index=False)

        return redirect("/admin")

    user = users[users["email"] == email].iloc[0]

    return render_template("adjust.html", user=user)

# -----------------------
# ADMIN ANALYTICS
# -----------------------

@app.route("/admin/analytics")
def admin_analytics():

    if "admin" not in session:
        return redirect("/login")

    trans = pd.read_csv("transactions.csv")

    deposit = len(trans[trans.type == "Deposit"])
    withdraw = len(trans[trans.type == "Withdraw"])
    transfer = len(trans[trans.type == "Transfer"])

    return render_template(
        "admin_analytics.html",
        deposit=deposit,
        withdraw=withdraw,
        transfer=transfer
    )

# -----------------------
# ADMIN REPORTS
# -----------------------
@app.route("/admin/reports")
def admin_reports():

    users = pd.read_csv("users.csv")
    transactions = pd.read_csv("transactions.csv")

    total_customers = len(users)
    total_balance = users["balance"].sum()

    total_deposits = transactions.loc[transactions["type"] == "Deposit", "amount"].sum()
    total_withdrawals = transactions.loc[transactions["type"] == "Withdraw", "amount"].sum()
    total_transfers = transactions.loc[transactions["type"] == "Transfer", "amount"].sum()

    return render_template(
        "admin_reports.html",
        total_customers=total_customers,
        total_balance=total_balance,
        total_deposits=total_deposits,
        total_withdrawals=total_withdrawals,
        total_transfers=total_transfers
    )



@app.route("/admin/download_customers")



@app.route("/download_report")   # ✅ second route add
def download_customers():

    if "admin" not in session:
        return redirect("/login")

    import pandas as pd
    from fpdf import FPDF
    from datetime import datetime

    users = pd.read_csv("users.csv")

    pdf = FPDF()
    pdf.add_page()

    # ✅ LOGO
    pdf.image("static/images/logo.jpg", 10, 8, 20)

    # ✅ BANK NAME
    pdf.set_font("Arial","B",18)
    pdf.cell(0,10,"YOUR BANK",0,1,"C")

    pdf.set_font("Arial","",12)
    pdf.cell(0,6,"Customer Management Report",0,1,"C")

    pdf.ln(10)

    # ✅ DATE
    date = datetime.now().strftime("%d-%m-%Y %H:%M")
    pdf.set_font("Arial","",10)
    pdf.cell(0,6,f"Date: {date}",0,1,"R")

    pdf.ln(5)

    # ✅ TABLE HEADER
    pdf.set_font("Arial","B",10)

    pdf.cell(40,8,"Name",1)
    pdf.cell(45,8,"Email",1)
    pdf.cell(35,8,"Account",1)
    pdf.cell(25,8,"Balance",1)
    pdf.cell(20,8,"Status",1)

    pdf.ln()

    pdf.set_font("Arial","",9)

    # ✅ TABLE DATA
    for u in users.itertuples():

        pdf.cell(40,8,str(u.name)[:20],1)
        pdf.cell(45,8,str(u.email)[:25],1)
        pdf.cell(35,8,str(u.account),1)

        # ✅ FIX: ₹ removed (latin-1 issue)
        pdf.cell(25,8,"Rs "+str(u.balance),1)

        pdf.cell(20,8,str(u.status),1)

        pdf.ln()

    pdf.ln(10)

    # ✅ TOTAL
    pdf.set_font("Arial","B",12)
    pdf.cell(0,8,f"Total Customers: {len(users)}",0,1)

    pdf.ln(15)

    # ✅ FOOTER
    pdf.set_font("Arial","",10)
    pdf.cell(0,6,"---------------------------------------------",0,1,"C")

    pdf.ln(3)

    pdf.cell(0,6,"This is a computer generated report.",0,1,"C")
    pdf.cell(0,6,"Thank You For Banking With Us.",0,1,"C")

    pdf.ln(10)

    # ✅ SIGNATURE
    pdf.cell(0,6,"Authorized Signature",0,1,"R")

    pdf.output("customers.pdf")

    return send_file("customers.pdf", as_attachment=True)
@app.route("/download_report")

def download_report():

    users = pd.read_csv("users.csv")
    transactions = pd.read_csv("transactions.csv")

    total_customers = len(users)
    total_balance = users["balance"].sum()

    total_deposits = transactions.loc[transactions["type"]=="Deposit","amount"].sum()
    total_withdrawals = transactions.loc[transactions["type"]=="Withdraw","amount"].sum()
    total_transfers = transactions.loc[transactions["type"]=="Transfer","amount"].sum()

    pdf = FPDF()
    pdf.add_page()

    # Logo
    pdf.image("static/images/logo.jpg",10,10,20)

    pdf.set_font("Arial","B",18)
    pdf.cell(0,10,"YOUR BANK",0,1,"C")

    pdf.set_font("Arial","",12)
    pdf.cell(0,10,"Official Bank Report",0,1,"C")

    pdf.ln(5)

    # Date
    pdf.set_font("Arial","",10)
    pdf.cell(0,10,"Date: "+datetime.now().strftime("%d-%m-%Y %H:%M"),0,1)

    pdf.ln(5)

    pdf.set_font("Arial","B",12)

    pdf.cell(0,10,f"Total Customers: {total_customers}",0,1)
    pdf.cell(0,10,f"Total Balance: Rs {total_balance}",0,1)
    pdf.cell(0,10,f"Total Deposits: Rs {total_deposits}",0,1)
    pdf.cell(0,10,f"Total Withdrawals: Rs {total_withdrawals}",0,1)
    pdf.cell(0,10,f"Total Transfers: Rs {total_transfers}",0,1)

    pdf.ln(10)

    # -------------------
    # Transactions Table
    # -------------------

    pdf.set_font("Arial","B",12)
    pdf.cell(0,10,"Recent Transactions",0,1)

    pdf.set_font("Arial","B",10)

    pdf.cell(40,8,"User",1)
    pdf.cell(30,8,"Type",1)
    pdf.cell(30,8,"Amount",1)
    pdf.cell(40,8,"From",1)
    pdf.cell(40,8,"To",1)
    pdf.ln()

    pdf.set_font("Arial","",9)

    for index,row in transactions.head(10).iterrows():
        pdf.cell(40,8,str(row["user"])[:15],1)
        pdf.cell(30,8,str(row["type"]),1)
        pdf.cell(30,8,"Rs "+str(row["amount"]),1)
        pdf.cell(40,8,str(row["from_account"])[:12],1)
        pdf.cell(40,8,str(row["to_account"])[:12],1)
        pdf.ln()

    pdf.ln(15)

    pdf.set_font("Arial","",10)
    pdf.cell(0,10,"This is a computer generated report.",0,1)

    pdf.cell(0,10,"Authorized Signature",0,1,"R")

    pdf.cell(0,10,"Customer Care: 1800-123-456",0,1)
    pdf.cell(0,10,"Email: support@yourbank.com",0,1)

    file="bank_report.pdf"

    pdf.output(file)

    return send_file(file,as_attachment=True)




@app.route("/download_excel")
def download_excel():

    users = pd.read_csv("users.csv")
    transactions = pd.read_csv("transactions.csv")

    report = {
        "Total Customers":[len(users)],
        "Total Balance":[users["balance"].sum()],
        "Total Deposits":[transactions.loc[transactions["type"]=="Deposit","amount"].sum()],
        "Total Withdrawals":[transactions.loc[transactions["type"]=="Withdraw","amount"].sum()],
        "Total Transfers":[transactions.loc[transactions["type"]=="Transfer","amount"].sum()]
    }

    df = pd.DataFrame(report)

    file_name="bank_report.xlsx"

    df.to_excel(file_name,index=False)

    return send_file(file_name,as_attachment=True)
# LOGOUT
# -----------------------

@app.route("/logout")
def logout():
    session.clear()
    session["logout_flag"] = True   # 🔥 hi line add kar
    return redirect("/")


@app.route("/contact")
def contact():
    return render_template("contact.html")

# -----------------------
# RUN
# -----------------------

if __name__=="__main__":
    app.run(debug=True)