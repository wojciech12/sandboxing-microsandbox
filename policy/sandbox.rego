# Generates a sandbox config from a profile name, then checks it against org rules.
package sandbox

import data.org

profiles := {
	"offline": {
		"image": "python:3.13-alpine",
		"cpus": 1,
		"memory_mib": 512,
		"max_duration_s": 300,
		"domains": [],
	},
	"python-deps": {
		"image": "python:3.13-alpine",
		"cpus": 2,
		"memory_mib": 1024,
		"max_duration_s": 900,
		"domains": ["pypi.org", "files.pythonhosted.org"],
	},
}

default config := {}

config := profiles[input.profile]

known_keys := {"image", "cpus", "memory_mib", "max_duration_s", "domains"}

# Negate only rules without arguments. `not f(config.x)` never fires when x is
# missing, which would let the config through.
deny contains "unknown profile" if not profiles[input.profile]

deny contains "image is not approved" if not image_ok

deny contains "cpus must be a whole number within the limit" if not cpus_ok

deny contains "memory must be a whole number within the limit" if not memory_ok

deny contains "lifetime must be a whole number of seconds, at most one hour" if not lifetime_ok

deny contains "domains must be a list" if not domains_ok

deny contains sprintf("domain %q is not approved", [d]) if {
	some d in config.domains
	not org.domain_approved(d)
}

# The Python side ignores what it does not know, so refuse it here.
deny contains sprintf("unknown setting %q", [k]) if {
	some k, _ in config
	not k in known_keys
}

image_ok if org.image_approved(config.image)

domains_ok if is_array(config.domains)

cpus_ok if whole_between(config.cpus, org.max_cpus)

memory_ok if whole_between(config.memory_mib, org.max_memory_mib)

lifetime_ok if whole_between(config.max_duration_s, 3600)

# Rego orders values across types (null < true < 1), so `x <= max` alone would
# accept null and booleans.
whole_between(x, maximum) if {
	is_number(x)
	x == floor(x)
	x >= 1
	x <= maximum
}

decision := {"allow": count(deny) == 0, "deny": deny, "config": config}
