# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import crops


class AgriSoilTest(Document):
	def validate(self):
		crops.validate_soil_test(self)
