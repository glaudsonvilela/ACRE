"""Calibração do controle. O único gancho especial é o mesmo respondente simulado."""
from colonia import Colony,make_policy
class CommonAPI(Colony):
    def generate(self,a,source):
        if source=='prometheus_mock':return make_policy(a.market,['neg','momentum5'],20)
        return super().generate(a,source)
