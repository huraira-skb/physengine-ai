from __future__ import annotations
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from engine import HeatInput, FluidInput, simulate_heat, simulate_fluid
from surrogate import estimate, train
from agent import run_agent, dispatch, AgentError

class PhysEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.client=TestClient(app)

    def test_dashboard_and_status(self):
        result=self.client.get("/")
        self.assertEqual(result.status_code,200)
        self.assertIn("Simulation workspace",result.text)
        self.assertTrue(self.client.get("/api/status").json()["native_engine"])

    def test_heat_native_api(self):
        response=self.client.post("/api/heat",json={"n":21})
        self.assertEqual(response.status_code,200)
        r=response.json()
        self.assertEqual(len(r["temperature"]),441)
        self.assertLessEqual(r["metrics"]["min"],r["metrics"]["mean"])
        self.assertLessEqual(r["metrics"]["mean"],r["metrics"]["max"])

    def test_fluid_native_api(self):
        r=self.client.post("/api/fluid",json={"n":24,"duration":.25}).json()
        self.assertEqual(len(r["u"]),576)
        self.assertEqual(len(r["v"]),576)
        self.assertEqual(len(r["omega"]),576)
        self.assertLess(r["metrics"]["divergence_linf"],1e-10)

    def test_validation_rejects_unknown_fields(self):
        r=self.client.post("/api/heat",json={"n":-1,"command":"anything"})
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.client.post("/api/fluid",json={"viscosity":0}).status_code,422)

    def test_surrogate_holdout(self):
        result=estimate(HeatInput())
        self.assertEqual(result["method"],"experimental_ridge_surrogate")
        validation=result["validation"]
        self.assertEqual(validation["train_samples"],40)
        self.assertEqual(validation["held_out_samples"],10)
        self.assertLess(validation["mean_normalized_mae"],.02)
        self.assertLess(validation["center_normalized_mae"],.02)

    def test_surrogate_fallback(self):
        result=estimate(HeatInput(n=21))
        self.assertEqual(result["method"],"native_solver_fallback")

    def test_agent_tool_calls_are_bounded_and_grounded(self):
        responses=iter([{"tool_calls":[{"id":"1","type":"function","function":{"name":"simulate_heat","arguments":"{\"n\":21}"}}]},
                        {"content":"The simulator completed."}])
        r=run_agent("Run a heat simulation.",completion=lambda messages,tools:next(responses))
        self.assertEqual(r["tool_trace"][0]["tool"],"simulate_heat")
        self.assertIn("metrics",r["tool_trace"][0]["result"])
        self.assertNotIn("temperature",r["tool_trace"][0]["result"])
        self.assertIn("error",dispatch("run_shell","{}"))
        self.assertIn("error",dispatch("simulate_heat",'{"n":999}'))

    def test_agent_rejects_tool_budget_excess(self):
        with self.assertRaises(AgentError):
            run_agent("Test",completion=lambda m,t:{"tool_calls":[{}, {}, {}]})

    def test_no_agent_configuration(self):
        with patch.dict("os.environ",{"PHYSENGINE_LLM_BASE_URL":"","PHYSENGINE_LLM_MODEL":""}):
            self.assertEqual(self.client.post("/api/agent",json={"prompt":"Run"}).status_code,503)
            self.assertFalse(self.client.get("/api/status").json()["agent_configured"])

if __name__=="__main__":unittest.main()
