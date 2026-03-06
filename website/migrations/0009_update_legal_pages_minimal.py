# Generated manually to update legal pages with minimal information

from django.db import migrations


def update_legal_pages_minimal(apps, schema_editor):
    """
    Met à jour les pages légales avec des informations minimales (sans exposer détails sensibles)
    """
    LegalPage = apps.get_model('website', 'LegalPage')
    
    # Mentions Légales - Version minimale
    try:
        mentions_legales = LegalPage.objects.get(slug='mentions-legales')
        mentions_legales.title_fr = 'Mentions Légales'
        mentions_legales.title_en = 'Legal Notice'
        mentions_legales.content_fr = '''
<h2>1. Présentation de l'Entreprise</h2>
<p><strong>Code, Growth Alive (CGA)</strong> est une entreprise technologique congolaise spécialisée dans les solutions numériques innovantes.</p>

<h2>2. Identification</h2>
<ul>
    <li><strong>Nom de l'entreprise :</strong> Code, Growth Alive (CGA)</li>
    <li><strong>Siège social :</strong> Bukavu, République Démocratique du Congo</li>
    <li><strong>Secteur d'activité :</strong> Technologies de l'information et services numériques</li>
</ul>

<h2>3. Objet Social</h2>
<p>CGA est spécialisée dans :</p>
<ul>
    <li>Le développement de solutions logicielles (web, mobile, applications métiers)</li>
    <li>La transformation digitale des entreprises et organisations</li>
    <li>Les services d'intelligence artificielle et d'analyse de données</li>
    <li>La formation professionnelle en technologies numériques</li>
    <li>Les infrastructures IT et solutions réseau</li>
    <li>La création graphique et le design multimédia</li>
</ul>

<h2>4. Contact</h2>
<ul>
    <li><strong>Site web :</strong> www.codegrowthalive.com</li>
    <li><strong>Email :</strong> contact@codegrowthalive.com</li>
    <li><strong>Téléphone :</strong> +243 983 728 624 / +243 970 075 385 / +243 894 097 071</li>
    <li><strong>Localisation :</strong> Bukavu, RD Congo</li>
</ul>

<h2>5. Hébergement</h2>
<p>Le site web www.codegrowthalive.com est hébergé par CGA sur ses propres infrastructures.</p>

<h2>6. Propriété Intellectuelle</h2>
<p>L'ensemble du contenu du site (textes, images, vidéos, logos, code source, etc.) est protégé par le droit d'auteur et appartient à CGA ou à ses partenaires. Toute reproduction, distribution, modification ou utilisation non autorisée est strictement interdite sans l'accord écrit préalable de CGA.</p>

<h2>7. Responsabilité</h2>
<p>CGA met tout en œuvre pour assurer l'exactitude et la mise à jour des informations diffusées sur ce site. Toutefois, nous ne pouvons garantir l'exactitude, la précision ou l'exhaustivité des informations mises à disposition.</p>
        '''
        mentions_legales.content_en = '''
<h2>1. Company Presentation</h2>
<p><strong>Code, Growth Alive (CGA)</strong> is a Congolese technology company specialized in innovative digital solutions.</p>

<h2>2. Identification</h2>
<ul>
    <li><strong>Company name:</strong> Code, Growth Alive (CGA)</li>
    <li><strong>Headquarters:</strong> Bukavu, Democratic Republic of Congo</li>
    <li><strong>Sector:</strong> Information technology and digital services</li>
</ul>

<h2>3. Corporate Purpose</h2>
<p>CGA specializes in:</p>
<ul>
    <li>Development of software solutions (web, mobile, business applications)</li>
    <li>Digital transformation of companies and organizations</li>
    <li>Artificial intelligence and data analysis services</li>
    <li>Professional training in digital technologies</li>
    <li>IT infrastructure and network solutions</li>
    <li>Graphic design and multimedia creation</li>
</ul>

<h2>4. Contact</h2>
<ul>
    <li><strong>Website:</strong> www.codegrowthalive.com</li>
    <li><strong>Email:</strong> contact@codegrowthalive.com</li>
    <li><strong>Phone:</strong> +243 983 728 624 / +243 970 075 385 / +243 894 097 071</li>
    <li><strong>Location:</strong> Bukavu, DR Congo</li>
</ul>

<h2>5. Hosting</h2>
<p>The website www.codegrowthalive.com is hosted by CGA on its own infrastructure.</p>

<h2>6. Intellectual Property</h2>
<p>All website content (texts, images, videos, logos, source code, etc.) is protected by copyright and belongs to CGA or its partners. Any reproduction, distribution, modification or unauthorized use is strictly prohibited without prior written consent from CGA.</p>

<h2>7. Liability</h2>
<p>CGA makes every effort to ensure the accuracy and updating of information published on this site. However, we cannot guarantee the accuracy, precision or completeness of the information made available.</p>
        '''
        mentions_legales.company_name = 'Code, Growth Alive (CGA)'
        mentions_legales.company_form = ''
        mentions_legales.registration_number = ''
        mentions_legales.headquarters_address = 'Bukavu, RD Congo'
        mentions_legales.share_capital = ''
        mentions_legales.legal_representative = ''
        mentions_legales.save()
        print("✓ Updated Mentions Légales (minimal version)")
    except LegalPage.DoesNotExist:
        print("⚠ Mentions Légales not found")
    
    # Politique de Confidentialité
    try:
        privacy = LegalPage.objects.get(slug='politique-confidentialite')
        privacy.content_fr = '''
<h2>1. Introduction</h2>
<p>La protection de vos données personnelles est une priorité pour Code, Growth Alive (CGA). Cette politique décrit comment nous collectons, utilisons et protégeons vos informations.</p>

<h2>2. Données Collectées</h2>
<p>Nous pouvons collecter les informations suivantes :</p>
<ul>
    <li><strong>Données d'identification :</strong> nom, prénom, email, téléphone</li>
    <li><strong>Données professionnelles :</strong> entreprise, fonction</li>
    <li><strong>Données de navigation :</strong> adresse IP, pages visitées, durée</li>
    <li><strong>Données de contact :</strong> messages, demandes de devis</li>
</ul>

<h2>3. Utilisation des Données</h2>
<p>Vos données sont utilisées pour :</p>
<ul>
    <li>Répondre à vos demandes de contact et devis</li>
    <li>Fournir nos services et solutions</li>
    <li>Améliorer l'expérience utilisateur sur notre site</li>
    <li>Vous informer de nos nouveautés (avec votre consentement)</li>
    <li>Respecter nos obligations légales</li>
</ul>

<h2>4. Protection des Données</h2>
<p>Nous mettons en œuvre des mesures de sécurité appropriées pour protéger vos données contre tout accès non autorisé, modification, divulgation ou destruction.</p>

<h2>5. Vos Droits</h2>
<p>Conformément à la législation en vigueur, vous disposez des droits suivants :</p>
<ul>
    <li>Droit d'accès à vos données</li>
    <li>Droit de rectification</li>
    <li>Droit à l'effacement</li>
    <li>Droit d'opposition au traitement</li>
    <li>Droit à la portabilité des données</li>
</ul>

<p>Pour exercer vos droits, contactez-nous à : <strong>contact@codegrowthalive.com</strong></p>

<h2>6. Cookies</h2>
<p>Notre site utilise des cookies pour améliorer votre expérience de navigation. Vous pouvez configurer votre navigateur pour refuser les cookies.</p>

<h2>7. Conservation des Données</h2>
<p>Nous conservons vos données personnelles uniquement pendant la durée nécessaire aux finalités pour lesquelles elles ont été collectées.</p>

<h2>8. Modifications</h2>
<p>Cette politique peut être modifiée. La version à jour est toujours disponible sur notre site web.</p>

<h2>9. Contact</h2>
<p>Pour toute question concernant cette politique, contactez-nous :</p>
<ul>
    <li><strong>Email :</strong> contact@codegrowthalive.com</li>
    <li><strong>Site web :</strong> www.codegrowthalive.com</li>
</ul>
        '''
        privacy.content_en = '''
<h2>1. Introduction</h2>
<p>Protecting your personal data is a priority for Code, Growth Alive (CGA). This policy describes how we collect, use and protect your information.</p>

<h2>2. Data Collected</h2>
<p>We may collect the following information:</p>
<ul>
    <li><strong>Identification data:</strong> name, first name, email, phone</li>
    <li><strong>Professional data:</strong> company, position</li>
    <li><strong>Navigation data:</strong> IP address, pages visited, duration</li>
    <li><strong>Contact data:</strong> messages, quote requests</li>
</ul>

<h2>3. Use of Data</h2>
<p>Your data is used to:</p>
<ul>
    <li>Respond to your contact and quote requests</li>
    <li>Provide our services and solutions</li>
    <li>Improve user experience on our site</li>
    <li>Inform you of our news (with your consent)</li>
    <li>Comply with our legal obligations</li>
</ul>

<h2>4. Data Protection</h2>
<p>We implement appropriate security measures to protect your data against unauthorized access, modification, disclosure or destruction.</p>

<h2>5. Your Rights</h2>
<p>In accordance with current legislation, you have the following rights:</p>
<ul>
    <li>Right of access to your data</li>
    <li>Right of rectification</li>
    <li>Right to erasure</li>
    <li>Right to object to processing</li>
    <li>Right to data portability</li>
</ul>

<p>To exercise your rights, contact us at: <strong>contact@codegrowthalive.com</strong></p>

<h2>6. Cookies</h2>
<p>Our site uses cookies to improve your browsing experience. You can configure your browser to refuse cookies.</p>

<h2>7. Data Retention</h2>
<p>We retain your personal data only for as long as necessary for the purposes for which it was collected.</p>

<h2>8. Changes</h2>
<p>This policy may be modified. The updated version is always available on our website.</p>

<h2>9. Contact</h2>
<p>For any questions regarding this policy, contact us:</p>
<ul>
    <li><strong>Email:</strong> contact@codegrowthalive.com</li>
    <li><strong>Website:</strong> www.codegrowthalive.com</li>
</ul>
        '''
        privacy.save()
        print("✓ Updated Politique de Confidentialité")
    except LegalPage.DoesNotExist:
        print("⚠ Privacy Policy not found")
    
    # Conditions d'Utilisation
    try:
        terms = LegalPage.objects.get(slug='conditions-utilisation')
        terms.content_fr = '''
<h2>1. Acceptation des Conditions</h2>
<p>En accédant et en utilisant le site www.codegrowthalive.com, vous acceptez les présentes conditions d'utilisation. Si vous n'acceptez pas ces conditions, veuillez ne pas utiliser notre site.</p>

<h2>2. Utilisation du Site</h2>
<p>Vous vous engagez à utiliser notre site de manière légale et respectueuse. Il est interdit de :</p>
<ul>
    <li>Tenter d'accéder de manière non autorisée à nos systèmes</li>
    <li>Utiliser le site pour des activités illégales ou frauduleuses</li>
    <li>Copier, reproduire ou distribuer notre contenu sans autorisation</li>
    <li>Perturber le fonctionnement du site ou des services</li>
    <li>Collecter des données d'autres utilisateurs sans leur consentement</li>
</ul>

<h2>3. Propriété Intellectuelle</h2>
<p>Tous les contenus du site (textes, images, logos, code, design) sont la propriété exclusive de CGA et sont protégés par les lois sur la propriété intellectuelle. Toute utilisation non autorisée est strictement interdite.</p>

<h2>4. Services et Prestations</h2>
<p>Les informations sur nos services sont fournies à titre indicatif. Nous nous réservons le droit de modifier nos offres à tout moment. Les conditions spécifiques de chaque prestation sont définies contractuellement avec chaque client.</p>

<h2>5. Limitations de Responsabilité</h2>
<p>CGA met tout en œuvre pour assurer la disponibilité et la sécurité du site, mais ne peut garantir :</p>
<ul>
    <li>Un accès ininterrompu au site</li>
    <li>L'absence d'erreurs ou de défauts</li>
    <li>La sécurité totale contre les virus ou attaques</li>
</ul>

<p>CGA ne saurait être tenue responsable des dommages directs ou indirects résultant de l'utilisation du site.</p>

<h2>6. Liens Externes</h2>
<p>Notre site peut contenir des liens vers des sites externes. CGA n'est pas responsable du contenu de ces sites tiers.</p>

<h2>7. Modification des Conditions</h2>
<p>Nous nous réservons le droit de modifier ces conditions à tout moment. Les modifications prennent effet dès leur publication sur le site.</p>

<h2>8. Loi Applicable</h2>
<p>Les présentes conditions sont régies par le droit congolais. Tout litige sera soumis aux tribunaux compétents de la République Démocratique du Congo.</p>

<h2>9. Contact</h2>
<p>Pour toute question concernant ces conditions :</p>
<ul>
    <li><strong>Email :</strong> contact@codegrowthalive.com</li>
    <li><strong>Site web :</strong> www.codegrowthalive.com</li>
</ul>
        '''
        terms.content_en = '''
<h2>1. Acceptance of Terms</h2>
<p>By accessing and using the website www.codegrowthalive.com, you accept these terms of use. If you do not accept these terms, please do not use our site.</p>

<h2>2. Use of the Site</h2>
<p>You agree to use our site in a legal and respectful manner. It is prohibited to:</p>
<ul>
    <li>Attempt to access our systems without authorization</li>
    <li>Use the site for illegal or fraudulent activities</li>
    <li>Copy, reproduce or distribute our content without permission</li>
    <li>Disrupt the operation of the site or services</li>
    <li>Collect data from other users without their consent</li>
</ul>

<h2>3. Intellectual Property</h2>
<p>All site content (texts, images, logos, code, design) is the exclusive property of CGA and is protected by intellectual property laws. Any unauthorized use is strictly prohibited.</p>

<h2>4. Services and Offerings</h2>
<p>Information about our services is provided for informational purposes. We reserve the right to modify our offers at any time. Specific conditions for each service are defined contractually with each client.</p>

<h2>5. Limitations of Liability</h2>
<p>CGA makes every effort to ensure the availability and security of the site, but cannot guarantee:</p>
<ul>
    <li>Uninterrupted access to the site</li>
    <li>Absence of errors or defects</li>
    <li>Total security against viruses or attacks</li>
</ul>

<p>CGA cannot be held responsible for direct or indirect damages resulting from the use of the site.</p>

<h2>6. External Links</h2>
<p>Our site may contain links to external sites. CGA is not responsible for the content of these third-party sites.</p>

<h2>7. Modification of Terms</h2>
<p>We reserve the right to modify these terms at any time. Modifications take effect upon publication on the site.</p>

<h2>8. Applicable Law</h2>
<p>These terms are governed by Congolese law. Any dispute will be submitted to the competent courts of the Democratic Republic of Congo.</p>

<h2>9. Contact</h2>
<p>For any questions regarding these terms:</p>
<ul>
    <li><strong>Email:</strong> contact@codegrowthalive.com</li>
    <li><strong>Website:</strong> www.codegrowthalive.com</li>
</ul>
        '''
        terms.save()
        print("✓ Updated Conditions d'Utilisation")
    except LegalPage.DoesNotExist:
        print("⚠ Terms of Use not found")
    
    # Statuts - Version très simplifiée
    try:
        statuts = LegalPage.objects.get(slug='statuts')
        statuts.title_fr = 'À Propos de CGA'
        statuts.title_en = 'About CGA'
        statuts.content_fr = '''
<h2>Entreprise</h2>
<p><strong>Code, Growth Alive (CGA)</strong> est une entreprise technologique congolaise créée en 2023, spécialisée dans les solutions numériques innovantes.</p>

<h2>Mission</h2>
<p>Notre mission est double :</p>
<ol>
    <li>Fournir des solutions technologiques robustes qui génèrent une croissance mesurable pour nos clients</li>
    <li>Contribuer au développement des compétences numériques en Afrique par l'éducation et la formation</li>
</ol>

<h2>Domaines d'Expertise</h2>
<ul>
    <li><strong>Développement logiciel :</strong> Applications web, mobile, ERP/CRM sur mesure</li>
    <li><strong>Intelligence Artificielle :</strong> Solutions IA et analyse de données</li>
    <li><strong>Design & Multimédia :</strong> Identité visuelle et production de contenus</li>
    <li><strong>Infrastructure IT :</strong> Réseaux, CCTV, maintenance</li>
    <li><strong>Formation :</strong> Programmation, Data Science, outils professionnels</li>
</ul>

<h2>Valeurs</h2>
<ul>
    <li><strong>Croissance (Growth) :</strong> Nous livrons des outils qui font grandir votre business</li>
    <li><strong>Innovation Pragmatique :</strong> Des solutions qui marchent réellement</li>
    <li><strong>Excellence & Agilité :</strong> Une équipe capable de s'adapter rapidement</li>
</ul>

<h2>Localisation</h2>
<p>Basée à Bukavu, en République Démocratique du Congo, CGA intervient sur l'ensemble du territoire national et à l'international.</p>

<h2>Contact</h2>
<ul>
    <li><strong>Site web :</strong> www.codegrowthalive.com</li>
    <li><strong>Email :</strong> contact@codegrowthalive.com</li>
    <li><strong>Téléphone :</strong> +243 983 728 624 / +243 970 075 385 / +243 894 097 071</li>
</ul>
        '''
        statuts.content_en = '''
<h2>Company</h2>
<p><strong>Code, Growth Alive (CGA)</strong> is a Congolese technology company created in 2023, specialized in innovative digital solutions.</p>

<h2>Mission</h2>
<p>Our mission is twofold:</p>
<ol>
    <li>Provide robust technology solutions that generate measurable growth for our clients</li>
    <li>Contribute to the development of digital skills in Africa through education and training</li>
</ol>

<h2>Areas of Expertise</h2>
<ul>
    <li><strong>Software Development:</strong> Web, mobile applications, custom ERP/CRM</li>
    <li><strong>Artificial Intelligence:</strong> AI solutions and data analysis</li>
    <li><strong>Design & Multimedia:</strong> Visual identity and content production</li>
    <li><strong>IT Infrastructure:</strong> Networks, CCTV, maintenance</li>
    <li><strong>Training:</strong> Programming, Data Science, professional tools</li>
</ul>

<h2>Values</h2>
<ul>
    <li><strong>Growth:</strong> We deliver tools that grow your business</li>
    <li><strong>Pragmatic Innovation:</strong> Solutions that actually work</li>
    <li><strong>Excellence & Agility:</strong> A team capable of adapting quickly</li>
</ul>

<h2>Location</h2>
<p>Based in Bukavu, Democratic Republic of Congo, CGA operates throughout the national territory and internationally.</p>

<h2>Contact</h2>
<ul>
    <li><strong>Website:</strong> www.codegrowthalive.com</li>
    <li><strong>Email:</strong> contact@codegrowthalive.com</li>
    <li><strong>Phone:</strong> +243 983 728 624 / +243 970 075 385 / +243 894 097 071</li>
</ul>
        '''
        statuts.company_name = 'Code, Growth Alive (CGA)'
        statuts.company_form = ''
        statuts.registration_number = ''
        statuts.headquarters_address = 'Bukavu, RD Congo'
        statuts.share_capital = ''
        statuts.legal_representative = ''
        statuts.save()
        print("✓ Updated Statuts (now 'À Propos de CGA')")
    except LegalPage.DoesNotExist:
        print("⚠ Statuts page not found")


def reverse_minimal_legal(apps, schema_editor):
    """
    Fonction de rollback (optionnelle)
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0008_update_site_settings'),
    ]

    operations = [
        migrations.RunPython(update_legal_pages_minimal, reverse_minimal_legal),
    ]
