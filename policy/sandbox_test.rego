package sandbox_test

import data.sandbox

good := sandbox.profiles["python-deps"]

decide(cfg) := decision if {
	decision := sandbox.decision with input as {"profile": "t"} with sandbox.profiles as {"t": cfg}
}

test_shipped_profiles_pass if {
	every name, _ in sandbox.profiles {
		sandbox.decision.allow with input as {"profile": name}
	}
}

test_unknown_profile_denied if not sandbox.decision.allow with input as {"profile": "nope"}

test_each_field_is_required if {
	every key in sandbox.known_keys {
		not decide(object.remove(good, [key])).allow
	}
}

test_unapproved_domain_denied if not decide(object.union(good, {"domains": ["example.com"]})).allow

test_unknown_setting_denied if not decide(object.union(good, {"privileged": true})).allow

cpu_msg := "cpus must be a whole number within the limit"

memory_msg := "memory must be a whole number within the limit"

lifetime_msg := "lifetime must be a whole number of seconds, at most one hour"

# [setting, bad value, the rule that must refuse it]
bad_values := [
	["cpus", 5, cpu_msg],
	["memory_mib", 8193, memory_msg],
	["max_duration_s", 3601, lifetime_msg],
	["image", "nginx:latest", "image is not approved"],
	["image", null, "image is not approved"],
	["domains", "pypi.org", "domains must be a list"],
	["domains", {"a": "pypi.org"}, "domains must be a list"],
	["domains", ["example.com"], `domain "example.com" is not approved`],
]

numeric := [["cpus", cpu_msg], ["memory_mib", memory_msg], ["max_duration_s", lifetime_msg]]

not_whole_positive := [null, true, false, 0, -1, 1.5, "1", [1], {}]

test_bad_values_denied_by_the_right_rule if {
	every case in bad_values {
		case[2] in decide(object.union(object.remove(good, [case[0]]), {case[0]: case[1]})).deny
	}
}

test_numbers_must_be_positive_whole_numbers if {
	every field in numeric {
		every value in not_whole_positive {
			field[1] in decide(object.union(object.remove(good, [field[0]]), {field[0]: value})).deny
		}
	}
}

test_values_at_the_limit_allowed if {
	decide(object.union(good, {"cpus": 4, "memory_mib": 8192, "max_duration_s": 3600})).allow
}

test_unknown_profile_gives_its_own_reason if {
	"unknown profile" in sandbox.decision.deny with input as {"profile": "nope"}
}
