import os, sys, random
from pymongo import MongoClient
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
MONGO_URI = "mongodb://mongo:27017/"

def load_from_db(collection_name):
    try:
        client = MongoClient(MONGO_URI)
        # AQUI ESTÁ A LIGAÇÃO CORRETA
        db = client.recruitment_db 
        collection = db[collection_name]
        documents = list(collection.find({}))
        client.close()
        print(f"Loaded {len(documents)} documents from '{collection_name}' collection.")
        return documents
    except Exception as e:
        print(f"Error connecting to MongoDB or reading from '{collection_name}': {e}")
        sys.exit(1)

# ... (o resto do seu código run_cli, score_candidate_by_ai, etc. continua igual) ...
def score_candidate_by_ai(candidate, job, llm_client):
    if int(candidate.get("experience_years", 0)) < int(job.get("min_experience", 0)): return -9999
    try:
        chain = (ChatPromptTemplate.from_messages([("system", "You are an expert recruiter... Your response MUST be ONLY the score number (e.g., '8.5')."),("human", "Job:\nTitle: {job_title}\nRequirements: {job_requirements}\n\nCandidate:\nRole: {candidate_role}\nExperience: {candidate_experience} years\nSkills: {candidate_skills}\nBio: {candidate_bio}\n\nScore (0.0 to 10.0):")])| llm_client | StrOutputParser())
        response = chain.invoke({ "job_title": job['title'], "job_requirements": job['requirements'], "candidate_role": candidate['role'], "candidate_experience": candidate.get('experience_years', 0), "candidate_skills": candidate.get('skills', ''), "candidate_bio": candidate.get('bio', '')})
        return float(response.strip().replace(',', '.'))
    except Exception as e:
        print(f"Warning: AI score failed for {candidate['name']}. Error: {e}"); return 0.0
def call_langchain_justification(candidate, job, llm_client):
    try:
        chain = (ChatPromptTemplate.from_messages([("system", "You are an assistant that recommends consultants clearly and concisely."),("human", "Generate a short justification (3 sentences) explaining why this candidate is recommended for the job, and add a note about potential gaps.\n\nJob: {job_title} ({job_requirements})\nCandidate: {candidate_name}, {candidate_role}, {candidate_experience} years of experience.")])| llm_client | StrOutputParser())
        justification = chain.invoke({"job_title": job['title'], "job_requirements": job['requirements'], "candidate_name": candidate['name'], "candidate_role": candidate['role'], "candidate_experience": candidate.get('experience_years', 0),})
        return justification.strip()
    except Exception:
        return None
def run_cli():
    if not OPENAI_API_KEY: print("Error: OPENAI_API_KEY not set."); sys.exit(1)
    jobs = load_from_db("jobs")
    candidates = load_from_db("candidates")
    if not jobs or not candidates: print("No data in DB. Please run seeding script."); sys.exit(1)
    llm_client = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.0, api_key=OPENAI_API_KEY)
    print("\n=== Available Jobs (showing first 5) ===")
    for j in jobs[:5]: print(f"{j['id']}: {j['title']}")
    job_id = input("Choose a job (id): ").strip()
    job = next((j for j in jobs if j["id"] == job_id), None)
    if not job: print("Invalid job. Exiting."); return
    print("\nEvaluating a sample of 50 candidates with AI...")
    candidate_sample = random.sample(candidates, min(50, len(candidates)))
    scored = [(score_candidate_by_ai(c, job, llm_client), c) for c in candidate_sample]
    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored or scored[0][0] < 0: print("\nNo suitable candidates found in sample."); return
    top_score, top_candidate = scored[0]
    print(f"\n== Result ==\nBest candidate from sample: {top_candidate['name']} (AI score: {top_score:.2f})")
    print("\nTop 3 candidates from sample:")
    for i, (s,c) in enumerate(scored[:3], start=1):
        print(f"{i}. {c['name']} - {c['role']} - AI score {s:.2f}")

if __name__ == "__main__":
    run_cli()