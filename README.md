# CS122-Fall2026-TermProject-Cindy-Amogh-Hrishi
CS 122 - Advanced Python Project

RUNNING THE PROJECT 
Set up the local environment 
Clone the GitHub repository or extract its ZIP. In VS Code, open the project folder that contains app.py, main.py, and requirements.txt. Open a terminal in that folder. Use a locally installed Python 3.12 interpreter or a compatible newer version. SQLite support comes with a standard Python installation. The program runs locally and needs no separate database server. 

1. Create a fresh virtual environment 
On macOS or Linux, run the following terminal commands. The new folder name avoids reusing the machine specific environment included in the archive.
 
python3 -m venv .venv-local 
source .venv-local/bin/activate 

On Windows, open Command Prompt in the project folder and use these commands instead. 

py -3 -m venv .venv-local 
.venv-local\Scripts\activate.bat 

2. Install the required packages

python -m pip install -r requirements.txt

The requirements file installs Flask, SQLAlchemy, pandas, Matplotlib, Seaborn, and python-dotenv. Continue in this activated terminal for the remaining steps.



Launch and check the application 

3. Create the local configuration and launch
 
The GitHub repository excludes .env. In VS Code, create a file named exactly .env beside app.py. Enter the line below, replace the example value with a long, randomly generated private string, and save the file before starting Flask. Keep this file local.

FLASK_SECRET_KEY=replace-with-your-own-random-string

Start the server in the project terminal. Leave it running and open the address below in a browser on the same computer. 

python app.py 
Browser address http://127.0.0.1:5001 

The bundled expenses_normalized.db should show 201 expenses. To reproduce the 200 row CSV result, use a separate copy of the project and rename that copy’s database before launch. The startup creates a fresh database and imports data/sample_data.csv. The older expenses.db is separate from the active ledger. 

4. Run the command line report 
Stop the web server with Ctrl+C. In the same terminal, run the command below. For a fresh database, launch the web app once first so it imports the CSV. If running only the command line workflow from an empty database, first copy data/sample_data.csv into the project folder under the name sample_data.csv. 

python main.py 

Read the total in the terminal. Open the charts folder to view spending_by_category.png and spending_by_month.png.
