# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import calculations as calc
from agri_smart.utils.weather import log_name


class AgriWeatherLog(Document):
	def autoname(self):
		# one log per farm and day: "Green Valley Farm-2026-11-20"
		self.name = log_name(self.farm, self.weather_date)

	def validate(self):
		if self.weather_code not in (None, "") and not self.conditions:
			self.conditions = calc.conditions(self.weather_code)
