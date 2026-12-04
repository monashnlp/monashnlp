---
title: "MonashNLP Lab - Publications"
layout: gridlay
excerpt: "MonashNLP Lab -- Publications."
sitemap: false
permalink: /publications/
---


<!-- Publications come from the "Publications" tab of the Google Sheet (synced into _data/publist.yml). -->

# Publications

## Group highlights

**At the end of this page, you can find the [full list of publications and patents](#full-list-of-publications). All papers are also available on [GoogleScholar](https://scholar.google.com/citations?hl=en&user=Perjx5EAAAAJ&view_op=list_works&sortby=pubdate).**

{% assign highlights = site.data.publist | where: "highlight", true %}
{% assign number_printed = 0 %}
{% for publi in highlights %}
{% assign even_odd = number_printed | modulo: 2 %}
{% if even_odd == 0 %}
<div class="row">
{% endif %}

<div class="col-sm-6 clearfix">
 <div class="well">
  <pubtit>{{ publi.title | escape }}</pubtit>
  {% if publi.image != "" %}
  <img src="{{ site.url }}{{ site.baseurl }}/{{ publi.image }}" class="img-responsive" width="33%" style="float: left; margin-right: 12px" alt="" />
  {% endif %}
  {% if publi.description != "" %}<p>{{ publi.description | escape }}</p>{% endif %}
  <p><em>{{ publi.authors | escape }}</em></p>
  <p><strong>{% if publi.url != "" %}<a href="{{ publi.url | escape }}">{{ publi.venue | escape }} {{ publi.year }}</a>{% else %}{{ publi.venue | escape }} {{ publi.year }}{% endif %}</strong></p>
 </div>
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

<p> &nbsp; </p>


## Full List of publications

{% assign current_year = "" %}
{% for publi in site.data.publist %}
{% if publi.year != current_year %}
{% assign current_year = publi.year %}
<h3>{{ current_year }}</h3>
{% endif %}
<p>
  {% if publi.url != "" %}<a href="{{ publi.url | escape }}">{{ publi.title | escape }}</a>{% else %}{{ publi.title | escape }}{% endif %}<br />
  <em>{{ publi.authors | escape }}</em><br />
  {{ publi.venue | escape }}{% if publi.year != "" %}, {{ publi.year }}{% endif %}
</p>
{% endfor %}
