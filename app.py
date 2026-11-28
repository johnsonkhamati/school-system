from flask import Flask, redirect
from school import school, init

app = Flask(__name__)
app.register_blueprint(school)
init()

@app.route("/")
def home():
    return redirect("/school/")

if __name__ == "__main__":
    app.run()
