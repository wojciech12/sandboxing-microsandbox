# What is approved on this machine. Other local policies can import this too.
package org

approved_domains := {"pypi.org", "files.pythonhosted.org"}

approved_images := {"python:3.13-alpine"}

max_cpus := 4

max_memory_mib := 8192

domain_approved(domain) if domain in approved_domains

image_approved(image) if image in approved_images
