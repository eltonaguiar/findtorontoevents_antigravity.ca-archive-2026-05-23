import subprocess
import sys
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - TOURNAMENT_ORCHESTRATOR - %(message)s')

def run_agent(agent_script):
    try:
        script_path = os.path.join(os.path.dirname(__file__), agent_script)
        logging.info(f"Launching {agent_script}...")
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        logging.info(f"{agent_script} completed. Output:\n{result.stdout}")
        if result.stderr:
            logging.error(f"{agent_script} Error:\n{result.stderr}")
    except Exception as e:
        logging.error(f"Failed to run {agent_script}: {e}")

if __name__ == "__main__":
    agents = [
        'agent1_macro.py',
        'agent2_legacy.py',
        'agent3_speculative.py',
        'agent4_crypto_audit.py'
    ]
    
    logging.info("Starting Masterplan Sub-Agent Orchestrator...")
    for agent in agents:
        run_agent(agent)
    logging.info("All Sub-Agents have completed their initialization routines.")
