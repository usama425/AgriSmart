"""Who sees which farm: managers, accountants and system managers see every farm; everyone else only the
farms they manage, created or are on the team of, in list views, documents, reports and the desk pages."""

import frappe

from agri_smart import api
from agri_smart.agri_crops.report.agri_crop_profitability import agri_crop_profitability
from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import permissions


class TestPermissions(AgriTestCase):
	def setUp(self):
		super().setUp()
		self.agronomist = f.user("Amani", ["Agri Agronomist"])
		self.outsider = f.user("Otieno", ["Agri Agronomist"])
		self.manager = f.user("Makena", ["Agri Manager"])
		self.worker_user = f.user("Wafula", ["Agri Field Worker"])
		farm = frappe.get_doc("Agri Farm", f.FARM)
		farm.append("members", {"user": self.agronomist, "farm_role": "Agronomist"})
		farm.append("members", {"user": self.worker_user, "farm_role": "Field Worker"})
		farm.save()
		f.farm(f.OTHER_FARM, "THF")
		self.mine = f.cycle(f.plot(f.FARM), area=1.0)
		self.theirs = f.cycle(f.plot(f.OTHER_FARM), area=1.0)

	def test_team_member_sees_only_their_farm(self):
		frappe.set_user(self.agronomist)
		self.assertEqual(set(frappe.get_list("Agri Crop Cycle", pluck="name")), {self.mine.name})
		self.assertEqual(set(frappe.get_list("Agri Farm", pluck="name")), {f.FARM})
		self.assertTrue(frappe.has_permission("Agri Crop Cycle", doc=self.mine.name))
		self.assertFalse(frappe.has_permission("Agri Crop Cycle", doc=self.theirs.name))

	def test_manager_sees_every_farm(self):
		frappe.set_user(self.manager)
		self.assertEqual(
			set(frappe.get_list("Agri Crop Cycle", pluck="name")), {self.mine.name, self.theirs.name}
		)
		self.assertTrue(permissions.can_access_farm(f.OTHER_FARM))

	def test_farm_manager_without_team_entry(self):
		frappe.db.set_value("Agri Farm", f.OTHER_FARM, "manager", self.outsider)
		self.assertTrue(permissions.can_access_farm(f.OTHER_FARM, self.outsider))
		self.assertFalse(permissions.can_access_farm(f.FARM, self.outsider))

	def test_pages_check_the_team(self):
		frappe.set_user(self.outsider)
		with self.assertRaises(frappe.PermissionError):
			api.farm_map(f.FARM)
		with self.assertRaises(frappe.PermissionError):
			api.planner(f.FARM)
		frappe.set_user(self.agronomist)
		self.assertEqual(api.farm_map(f.FARM)["farm"]["name"], f.FARM)

	def test_reports_only_show_their_farm(self):
		frappe.set_user(self.agronomist)
		_columns, data, *_rest = agri_crop_profitability.execute({})
		self.assertEqual({row.crop_cycle for row in data}, {self.mine.name})

	def test_field_worker_cannot_close_a_cycle(self):
		frappe.set_user(self.worker_user)
		with self.assertRaises(frappe.PermissionError):
			api.close_cycle(self.mine.name, "Abandoned")

	def test_worker_login_gets_the_field_worker_role(self):
		login = f.user("Kiprop")
		f.worker(name="Kiprop Tester", login=login)
		self.assertIn("Agri Field Worker", frappe.get_roles(login))

	def test_team_twice_is_refused(self):
		farm = frappe.get_doc("Agri Farm", f.FARM)
		farm.append("members", {"user": self.agronomist, "farm_role": "Field Worker"})
		with self.assertRaises(frappe.ValidationError):
			farm.save()
