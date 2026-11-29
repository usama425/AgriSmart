"""Shared base class: the installer's roles, crops, fertilisers and settings, rolled back after every test."""

import frappe

try:
	from frappe.tests import IntegrationTestCase
except ImportError:  # Frappe 15 before the test classes were split out
	from frappe.tests.utils import FrappeTestCase as IntegrationTestCase

from agri_smart.tests import factories


class AgriTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		factories.setup()
		factories.farm()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		factories.reset_caches()

	def cycle_value(self, cycle, field):
		return frappe.db.get_value("Agri Crop Cycle", cycle if isinstance(cycle, str) else cycle.name, field)
