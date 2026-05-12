from flask import Flask, request, redirect, url_for, render_template, flash, session
from flask_session import Session
from otp import genotp
from cmail import sendmail
from stoken import endata, dndata
import mysql.connector
import flask_excel as excel

# Database Connection
mydb = mysql.connector.connect(
    user='root',
    password='Shyam@268',
    host='localhost',
    database='snm'
)

# Flask App
app = Flask(__name__)
excel.init_excel(app)
app.secret_key = 'shyam268'

# Session Configuration
app.config['SESSION_TYPE'] = 'filesystem'
Session(app)

# ---------------- HOME ---------------- #
@app.route('/')
def home():
    return render_template('welcome.html')

# ---------------- REGISTER ---------------- #
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['name']
        useremail = request.form['email']
        userpassword = request.form['password']

        try:
            cursor = mydb.cursor()
            cursor.execute(
                'SELECT COUNT(usermail) FROM userdata WHERE usermail=%s',
                [useremail]
            )
            count_email = cursor.fetchone()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not verify email')
            return redirect(url_for('register'))
        else:
            if count_email[0] == 0:
                gotp = genotp()

                userdata = {
                    'username': username,
                    'usermail': useremail,
                    'userpassword': userpassword,
                    'server_otp': gotp
                }

                subject = "SNM APP VERIFICATION"
                body = f"Use this OTP for verification: {gotp}"

                sendmail(
                    to=useremail,
                    subject=subject,
                    body=body
                )

                flash('OTP sent to your email')

                return redirect(
                    url_for(
                        'otpverification',
                        serverotp=endata(userdata)
                    )
                )
            else:
                flash('Email already exists')
                return redirect(url_for('register'))

    return render_template('register.html')

# ---------------- OTP VERIFICATION ---------------- #
@app.route('/otpverification/<serverotp>', methods=['GET', 'POST'])
def otpverification(serverotp):
    try:
        de_data = dndata(serverotp)
    except Exception as e:
        print(e)
        flash('Could not verify OTP')
        return redirect(url_for('register'))
    else:
        if request.method == 'POST':
            user_otp = request.form['otp']

            if user_otp == de_data['server_otp']:
                try:
                    cursor = mydb.cursor()
                    cursor.execute(
                        '''
                        INSERT INTO userdata
                        (username, usermail, userpassword)
                        VALUES (%s, %s, %s)
                        ''',
                        (
                            de_data['username'],
                            de_data['usermail'],
                            de_data['userpassword']
                        )
                    )
                    mydb.commit()
                    cursor.close()
                except Exception as e:
                    print(e)
                    flash('Registration Failed')
                    return redirect(url_for('register'))
                else:
                    flash('Registered Successfully')
                    return redirect(url_for('login'))
            else:
                flash('Invalid OTP')
                return redirect(url_for('otpverification', serverotp=serverotp))

    return render_template('otp.html')

# ---------------- LOGIN ---------------- #
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_email = request.form['email']
        login_password = request.form['password']

        try:
            cursor = mydb.cursor()
            cursor.execute(
                '''
                SELECT userpassword
                FROM userdata
                WHERE usermail=%s
                ''',
                [login_email]
            )
            stored_password = cursor.fetchone()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not verify email')
            return redirect(url_for('login'))
        else:
            if stored_password:
                if stored_password[0] == login_password:
                    session['user'] = login_email
                    flash('Login Successful')
                    return redirect(url_for('dashboard'))
                else:
                    flash('Wrong Password')
                    return redirect(url_for('login'))
            else:
                flash('Email does not exist')
                return redirect(url_for('login'))

    return render_template('login.html')

# ---------------- DASHBOARD ---------------- #
@app.route('/dashboard')
def dashboard():
    if not session.get('user'):
        flash('Please login first')
        return redirect(url_for('login'))
    return render_template('dashboard.html')

# ---------------- LOGOUT ---------------- #
@app.route('/logout')
def logout():
    if session.get('user'):
        session.pop('user')
        flash('Logged out successfully')
        return redirect(url_for('login'))
    else:
        flash('Please login first')
        return redirect(url_for('login'))

# ---------------- ADD NOTES ---------------- #
@app.route('/addnotes', methods=['GET', 'POST'])
def addnotes():
    if not session.get('user'):
        flash('Please login first')
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']

        try:
            cursor = mydb.cursor(buffered=True)
            cursor.execute(
                '''
                SELECT userid
                FROM userdata
                WHERE usermail=%s
                ''',
                [session.get('user')]
            )
            user_id = cursor.fetchone()

            if user_id:
                cursor.execute(
                    '''
                    INSERT INTO notesdata
                    (notes_title, notes_description, userid)
                    VALUES (%s, %s, %s)
                    ''',
                    [title, description, user_id[0]]
                )
                mydb.commit()
                cursor.close()
                flash('Notes added successfully')
                return redirect(url_for('addnotes'))
            else:
                flash('User not found')
                return redirect(url_for('addnotes'))

        except Exception as e:
            print(e)
            flash('Could not store notes')
            return redirect(url_for('addnotes'))

    return render_template('addnotes.html')

# ---------------- VIEW ALL NOTES ---------------- #
@app.route('/viewallnotes')
def viewallnotes():
    if not session.get('user'):
        flash('Please login first')
        return redirect(url_for('login'))

    try:
        cursor = mydb.cursor(buffered=True)

        cursor.execute(
            '''
            SELECT userid
            FROM userdata
            WHERE usermail=%s
            ''',
            [session.get('user')]
        )
        user_id = cursor.fetchone()

        if user_id:
            cursor.execute(
                '''
                SELECT notesid, notes_title, notes_description, created_at
                FROM notesdata
                WHERE userid=%s
                ORDER BY notesid DESC
                ''',
                [user_id[0]]
            )
            stored_allnotesdata = cursor.fetchall()
            cursor.close()
            return render_template('viewallnotes.html', files_data=stored_allnotesdata)
        else:
            flash('User not found')
            return redirect(url_for('dashboard'))

    except Exception as e:
        print(e)
        flash('Could not fetch notes details')
        return redirect(url_for('dashboard'))
    
    
@app.route('/viewnotes/<nid>')
def viewnotes(nid):
    if not session.get('user'):
        flash('please login to access view notes page')
        return redirect(url_for('login'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where usermail=%s', [session.get('user')])
        user_id=cursor.fetchone()[0] #(1) or (2)
        cursor.execute('select notesid, notes_title, notes_description, created_at from notesdata where userid=%s and notesid=%s',[user_id, nid])
        stored_notesdata=cursor.fetchone()  #it will return a single tuple like ('title1', 'description1', '2023-09-01 10:00:00')
        print(stored_notesdata)
        cursor.close()
    except Exception as e:
        print(e)
        flash('could not fetch notesdata details')
        return redirect(url_for('dashboard'))
    else:
        return render_template('viewnotes.html', stored_notesdata=stored_notesdata)
@app.route('/deletenotes/<nid>')
def deletenotes(nid):
    if not session.get('user'):
        flash('please login to access delete notes')
        return redirect(url_for('login'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where usermail=%s', [session.get('user')])
        user_id=cursor.fetchone()[0] #(1) or (2)
        cursor.execute('delete from notesdata where userid=%s and notesid=%s',[user_id, nid])
        mydb.commit()
        cursor.close()
    except Exception as e:
        print(e)
        flash('could not delete notesdata details')
        return redirect(url_for('dashboard'))
    else:
        flash('notes deleted successfully')
        return redirect(url_for('viewallnotes'))  
    
@app.route('/updatenotes/<nid>',methods=['GET','POST'])
def updatenotes(nid):
    if not session.get('user'):
        flash('pls login to access to update notes')
        return redirect(url_for('login'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where usermail=%s',[session.get('user')])
        user_id=cursor.fetchone()[0]
        cursor.execute('select notesid,notes_title,notes_description,created_at from notesdata where userid=%s and notesid=%s',[user_id,nid])
        stored_notesdata=cursor.fetchone()
        print(stored_notesdata)
        cursor.close()
    except Exception as e:
        print(e)
        flash('Could not fetch notes details')
        return redirect(url_for('viewallnotes'))
    else:
        if request.method=='POST':
            updated_title=request.form['title']
            updated_description=request.form['description']
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('select userid from userdata where usermail=%s',[session.get('user')])
                user_id=cursor.fetchone()
                if user_id[0]:
                    cursor.execute('update notesdata set notes_title=%s,notes_description=%s where userid=%s and notesid=%s',[updated_title,updated_description,user_id[0],nid])
                    mydb.commit()
                    cursor.close()
                else:
                    flash('could not fetch user details')
                    return redirect(url_for('updatednotes',nid=nid))
            except Exception as e:
                print(e)
                flash('Could not update notes details')
                return redirect(url_for('updatenotes',nid=nid))
            else:
                flash('Notes updates successfully')
                return redirect(url_for('updatenotes',nid=nid))   
        return render_template('updatenotes.html',stored_notesdata=stored_notesdata)
@app.route('/getexceldata')
def getexceldata():
    if not session.get('user'):
        flash('pls login to view notes details')
        return redirect(url_for('login'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where usermail=%s',[session.get('user')])
        user_id=cursor.fetchone()[0]
        cursor.execute('select notesid,notes_title,notes_description,created_at from notesdata where userid=%s',[user_id])
        stored_allnotesdata=cursor.fetchall()
        #print(stored_allnotesdata)
        cursor.close()
    except Exception as e:
        print(e)
        flash('Could not note details')
        return redirect(url_for('dashboard'))
    else:
        array_data=[list(i) for i in stored_allnotesdata] #list of list
        columns=['Notesid','NotesTitle','NotesDescription','Created_at']
        array_data.insert(0,columns)
        return excel.make_response_from_array(array_data,'xlsx',flie_name='Allnotedata')
if __name__ == '__main__':
    app.run(debug=True, use_reloader=True)