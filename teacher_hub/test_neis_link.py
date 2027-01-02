"""Test the live connector without external network access."""
from unittest import TestCase
import httpx
from public_site.neis_link import valid, fetch_page


class LiveLink(TestCase):
    query = dict(ATPT_OFCDC_SC_CODE="T10",SD_SCHUL_CODE="9296185",GRADE="2",
                 TI_FROM_YMD="20261101",TI_TO_YMD="20261130",pSize="1000",Type="json",pIndex="1")

    def test_allowed_sources_and_bounds(self):
        for name in ("elsTimetable","misTimetable","hisTimetable"):
            self.assertTrue(valid(name,self.query))
        self.assertFalse(valid("anything",self.query))
        for change in ({"GRADE":"8"},{"TI_TO_YMD":"20261205"},{"pIndex":"0"},
                       {"KEY":"unexpected"},{"text":"학교 공문"},{"TI_FROM_YMD":"20261131"}):
            self.assertFalse(valid("misTimetable",{**self.query,**change}))

    def test_fixed_destination_and_field_filter(self):
        def respond(req):
            self.assertEqual(req.url.host,"open.neis.go.kr")
            self.assertEqual(req.url.path,"/hub/misTimetable")
            self.assertNotIn("authorization",req.headers)
            return httpx.Response(200,json={"misTimetable":[{"head":[{"list_total_count":1}]},
                                  {"row":[{"GRADE":"2","ITRT_CNTNT":"수학","extra":"omit"}]}]})
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            result=fetch_page(client,"dummy","misTimetable",self.query)
        self.assertEqual(result,{"total":1,"rows":[{"GRADE":"2","ITRT_CNTNT":"수학"}]})

    def test_no_data_is_not_a_quota_error(self):
        for code,expected in (("INFO-200",{"rows":[],"total":0}),("ERROR-335",{"error":"busy"})):
            def reply(_):
                return httpx.Response(200,json={"RESULT":{"CODE":code}})
            with httpx.Client(transport=httpx.MockTransport(reply)) as client:
                self.assertEqual(fetch_page(client,"dummy","misTimetable",self.query),expected)

    def test_incomplete_response_is_not_accepted(self):
        def reply(_):
            return httpx.Response(200,json={"misTimetable":[{"head":[{"list_total_count":2}]},{"row":[]}]})
        with httpx.Client(transport=httpx.MockTransport(reply)) as client:
            self.assertEqual(fetch_page(client,"dummy","misTimetable",self.query),{"error":"partial"})
