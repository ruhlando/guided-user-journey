# ETAS Download Search Improvement Project

This repository contains the project to improve the search function within the Download Center of the ETAS website (etas.com).

The project was developed as part of an integration seminar at the **DHWB Heilbronn** in cooperation with **Etas**. Currently, documents on the website are difficult to find because the existing search does not function well.

Using a **Design Thinking** approach, we identified the core problem and developed an **MVP** that improves the search and provides a chatbot to answer user questions.

The current live version of the project can be found at: **[https://etas.dev-depot.de](https://etas.dev-depot.de)**

## 📍 Project Status

This project is an **MVP (Minimum Viable Product)** and **Proof of Concept (POC)**. The core functionalities (ETL, Embedding, Search, Chatbot-Agent) are implemented. The frontend is a simple mockup for demonstration purposes and is not connected to a productive system.

The primary goal for the next development phase is listed in the **TODOs** section.

## 🛠️ Technology Stack

* **Backend:** FastAPI
* **LLM Framework:** LangChain
* **Vector Database:** ChromaDB (Cloud-hosted)
* **Frontend:** HTML/CSS/JavaScript (Mockup)
* **Models & Provider:**
    * **Provider:** Bosch LLM Farm
    * **Generation Model:** gpt-4o-mini
    * **Embedding Model:** text-embedding-3-small

## 🏛️ Miro Board

The entire Design Thinking process was documented on the following Miro Board:

[https://miro.com/app/board/uXjVJDQFUpQ=/](https://miro.com/app/board/uXjVJDQFUpQ=/)

---

## 📁 Directory Structure

The directory is structured as follows:

| Directory | Description |
| :--- | :--- |
| `backend/` | Contains the entire backend structure. |
| `docs/` | Contains relevant documentation. |
| `frontend/` | Frontend as a mockup. |
| `test_prompts/` | Contains various prompts that can be used for testing. |
| `backend/jobs` | All scripts necessary for web scraping and enriching metadata. |
| `docs/external/` | Documentation from Etas that was made available to us. |

### File Explanations

* `backend/main.py`: The main FastAPI file. This is used to start the server and load the agent and search functionalities.
* `backend/agent.py`: The Agent. This file contains the system prompt and defines the tools available to the agent (using LangChain). It can also be used via CLI for local testing.
* `backend/vector_store_search`: Contains the functions for embedding the **downloads** and the corresponding search. Operable via CLI -> `python vector_store_search.py -help ` for assistance.
* `backend/vector_store_search_pdf`: Contains the functions for embedding the **PDFs** and the corresponding search. Operable via CLI -> `python vector_store_search_pdf.py -help ` for assistance.
* `chromaDB_helper.py`: A simple tool for managing ChromaDB.
* `requirements.txt`: Contains all necessary Python dependencies.

___

![Architecure](./docs/images/architecture.png)

___

### ⚙️ Jobs (ETL Process)

The scripts in the `jobs` directory are used to scrape information from the Etas website and enrich it with additional data. These scripts represent the **ETL process** that runs before the information is embedded.

1.  **`crawl_data.py`**: Retrieves the JSON file that is loaded when navigating to the Etas download page. It then filters out all folders, loads their respective data, and appends this data to the main JSON.

2.  **`create_testdata` [Optional]**: This script can be used to reduce the dataset size for testing purposes. The `count` variable specifies the number of records to use.

3.  **`extract_needed_data.py`**: Filters only the data relevant for the embedding process and saves it to a new JSON file. **IMPORTANT!** If `create_testdata` was run previously, the `input_file` name must be adjusted either via the CLI or manually in the script!

4.  **`create_embedding_data.py`**: Enriches the metadata using an LLM (via Bosch LLM Farm). This process helps classify documents (e.g., as product information, an FAQ, or a patch) and extract the specific product name. This data is primarily derived from the document descriptions, so its quality is dependent on the source descriptions.

5.  **`download_files.py`**: By default, this script downloads all `.pdf` files located in the FAQ folder. The file type is identified using Magic Bytes and can be changed to other file types if
    necessary. The download path can also be adjusted.

___

![Data Preparation](./docs/images/data-prep.png)

___

## 🚀 How to Run

The current project status can always be found and tested at **etas.dev-depot.de**.

There are several ways to start this project:

1.  **Local DB CLI Setup**: A local database is created/used. This is only suitable for small tests, as the data must be embedded locally.
2.  **CLI Setup**: The agent is controlled via the CLI, connecting to the cloud-hosted ChromaDB.
3.  **Frontend Setup**: Uses the mock-frontend. This setup is well-suited for presentations.

### 1. Local DB CLI Setup

1.  Setup a virtual environment (Python 3.11 or 3.12 recommended).
2.  Install dependencies: `pip install -r requirements.txt`
3.  Set your API-KEY (for the Bosch LLM Farm, ask the project lead):
    * **Mac/Linux:** `export FARM_API_KEY=xyz`
    * **Windows (Command Prompt):** `set FARM_API_KEY=xyz`
    * **Windows (PowerShell):** `$env:FARM_API_KEY="xyz"`
    * **Alternatively:** Create a `.env` file in the root directory and add `FARM_API_KEY=xyz`.
4.  In `vector_store_search.py` and `vector_store_search_pdf.py`, the chroma client must be swapped. Comment out the existing (remote) client and activate the (currently commented-out) local client. You can simply search for "chroma_client" in those files.
5.  Run the agent: `python agent.py`

### 2. CLI Setup (Cloud DB)

1.  Setup a virtual environment (Python 3.12 or 3.13 recommended).
2.  Install dependencies: `pip install -r requirements.txt`
3.  Set your API-KEY (see step 3 above).
4.  Open a new terminal and establish an SSH tunnel to the ChromaDB:
    `ssh -N -L 8000:localhost:8000 chroma@89.58.11.218`
5.  Enter the password for the 'chroma' user (ask the project lead for this password).
6.  Run the agent: `python agent.py`

### 3. Frontend Setup (Cloud DB)

1.  Setup a virtual environment (Python 3.11 or 3.12 recommended).
2.  Install dependencies: `pip install -r requirements.txt`
3.  Set your API-KEY (see step 3 above).
4.  Open a new terminal and establish an SSH tunnel to the ChromaDB:
    `ssh -N -L 8000:localhost:8000 chroma@89.58.11.218`
5.  Enter the password for the 'chroma' user (ask the project lead).
6.  Start the FastAPI server:
    `uvicorn main:app --reload --port 8001`
7.  The FastAPI documentation (Swagger UI) is now available at [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs).
8. Open `frontend/html/js/index.js` in your code editor. In the configuration section, comment out the remote API URL and uncomment the local API URL. 
    Do this for both endpoints (/chat and /search). 
9.  Open `frontend/html/index.html` in your browser to use the mockup.

---

## ✅ TODOs

### Phase 1: Before Go-Live

* [ ] **Automate Crawl-Jobs:**
  * Automate the `jobs` scripts: The scripts should run daily, using hash values to check for changes in the source data. If changes are detected, the embeddings must be updated automatically (i.e., embed new documents, re-embed changed ones, and delete removed ones).
* [ ] **Fix Download Functionality:**
  * Build a function that returns the ID of the found document, builds the download token from it, and sends this token to the frontend. (Currently, only the document *title* is returned, which is why the download functionality is not working).
* [ ] **Connect Qdrant:** Integrate the Qdrant vector database.
* [ ] **Persist Chat-DB:** Ensure chat history and database states are persistent.
* [ ] **Conduct User Tests:** Validate the system with actual users.
* [ ] **Optimize Performance:** Improvements for response speed and resource efficiency.
* [ ] **Implementation on etas.com:** Final deployment and integration on the main website.

### Phase 2: After Go-Live (Roadmap)

* [ ] **Embed Additional Documents:** Expand the scope to include more data sources (e.g., Known Issue Reports).
* [ ] **Content Expansion Strategy:** Develop a concept for integrating further information, such as specific product details.
* [ ] **IDE Integration:** Setup an **MCP-Server** (Model Context Protocol) to allow connection with IDEs.
* [ ] **Monitoring & Analytics:** Implement tools to monitor system usage and evaluate chat histories.

---

## 👥 Authors and Acknowledgment

The following members of the DHBW Heilbronn team contributed to this project:

* Fabio Ruhland (fab.ruhland.23@heilbronn.dhbw.de)
* Leonard Schmid (leo.schmid.23@heilbronn.dhbw.de)
* Lisa Benning
* Marcel Pottharst
* Edanur Atak
* Thorge Huhn
* Dominik Remmele
* Luis Brenner

We are happy to assist with the handover. Please feel free to reach out to us with any questions regarding the code, architecture, or the original design thinking process.

---

## 📄 License

This project was developed for ETAS GmbH in cooperation with DHBW Heilbronn. All rights are reserved. Please contact ETAS for any questions regarding usage or licensing.