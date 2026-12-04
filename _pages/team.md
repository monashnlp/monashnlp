---
title: "MonashNLP Lab - Team"
layout: gridlay
excerpt: "MonashNLP Lab: Team members"
sitemap: false
permalink: /team/
---

<!-- Team members come from the "People" tab of the Google Sheet (synced into _data/people.yml). -->

# Group Members

 **We are looking for new PhD students, Postdocs to join the team** [(see openings)]({{ site.url }}{{ site.baseurl }}/vacancies) **!**

{% assign groups = "Staff,Students,Visitors,Alumni" | split: "," %}

Jump to {% for g in groups %}{% assign members = site.data.people | where: "group", g %}{% if members.size > 0 %}[{{ g | downcase }}](#{{ g | downcase }}) {% endif %}{% endfor %}

{% for g in groups %}
{% assign members = site.data.people | where: "group", g %}
{% if members.size > 0 %}

## {{ g }}

{% assign number_printed = 0 %}
{% for member in members %}
{% assign even_odd = number_printed | modulo: 2 %}
{% if even_odd == 0 %}
<div class="row">
{% endif %}

<div class="col-sm-6 clearfix">
  {% if member.photo != "" %}
  <img src="{{ site.url }}{{ site.baseurl }}/{{ member.photo }}" class="img-responsive" width="25%" style="float: left; margin-right: 12px" alt="{{ member.name | escape }}" />
  {% else %}
  <img src="{{ site.url }}{{ site.baseurl }}/images/dummy.png" class="img-responsive" width="25%" style="float: left; margin-right: 12px" alt="" />
  {% endif %}
  <h4>{% if member.homepage != "" %}<a href="{{ member.homepage | escape }}">{{ member.name | escape }}</a>{% else %}{{ member.name | escape }}{% endif %}</h4>
  <i>{{ member.role | escape }}</i>
  {% if member.topics != "" %}
  <p style="overflow: hidden"><b>Research topics:</b> {{ member.topics | escape }}</p>
  {% endif %}
</div>

{% assign number_printed = number_printed | plus: 1 %}
{% if even_odd == 1 %}
</div>
{% endif %}
{% endfor %}

{% assign even_odd = number_printed | modulo: 2 %}
{% if even_odd == 1 %}
</div>
{% endif %}

{% endif %}
{% endfor %}
