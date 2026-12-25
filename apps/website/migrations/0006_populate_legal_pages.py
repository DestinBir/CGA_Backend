# Generated manually

from django.db import migrations


def create_legal_pages(apps, schema_editor):
    LegalPage = apps.get_model('website', 'LegalPage')
    
    # Mentions légales
    LegalPage.objects.get_or_create(
        slug='mentions-legales',
        defaults={
            'title_fr': 'Mentions Légales',
            'title_en': 'Legal Notice',
            'page_type': 'legal',
            'company_name': 'CODE, GROWTH ALIVE « CGA »',
            'company_form': 'Société par Actions Simplifiée (SAS)',
            'registration_number': 'À compléter lors de l\'immatriculation au RCCM',
            'headquarters_address': '14, Avenue Mulendema, Quartier Cahi, Commune d\'Ibanda, Bukavu, Sud-Kivu, République Démocratique du Congo',
            'share_capital': 'À déterminer par les statuts',
            'legal_representative': 'Le Président de la Société',
            'content_fr': '''
<h2>1. Présentation de la Société</h2>
<p><strong>Code, Growth Alive (CGA)</strong> est une Société par Actions Simplifiée (SAS) de droit congolais, constituée et immatriculée suivant les dispositions de l'Acte Uniforme relatif au droit des sociétés commerciales et du Groupement d'Intérêt Economique (AUSCGIE).</p>

<h2>2. Identification</h2>
<ul>
    <li><strong>Dénomination sociale :</strong> CODE, GROWTH ALIVE « CGA »</li>
    <li><strong>Forme juridique :</strong> Société par Actions Simplifiée (SAS)</li>
    <li><strong>Siège social :</strong> 14, Avenue Mulendema, Quartier Cahi, Commune d'Ibanda, Bukavu, Sud-Kivu, RDC</li>
    <li><strong>Durée :</strong> 99 ans à compter de son immatriculation au Registre de Commerce et du Crédit Mobilier</li>
    <li><strong>Exercice social :</strong> Du 1er janvier au 31 décembre de chaque année</li>
</ul>

<h2>3. Objet Social</h2>
<p>La Société a pour objet, tant en République Démocratique du Congo qu'à l'étranger :</p>
<ul>
    <li>Le développement, la conception, la vente et la mise en œuvre de solutions logicielles et applications informatiques</li>
    <li>La création et le développement de sites web, applications mobiles et plateformes numériques</li>
    <li>La fourniture de services d'intelligence artificielle, d'analyse de données et de solutions technologiques innovantes</li>
    <li>Le conseil et l'accompagnement en transformation digitale des entreprises</li>
    <li>La formation professionnelle en technologies de l'information et de la communication</li>
    <li>L'installation, la maintenance et le support technique de systèmes informatiques</li>
    <li>La conception graphique, le design multimédia et la production de contenus numériques</li>
    <li>Et généralement, toutes opérations commerciales, industrielles, financières, mobilières ou immobilières se rattachant directement ou indirectement à l'objet social</li>
</ul>

<h2>4. Contact</h2>
<ul>
    <li><strong>Email :</strong> contact@cga.cd</li>
    <li><strong>Téléphone :</strong> +243 905 250 715</li>
    <li><strong>Site web :</strong> www.cga.cd</li>
</ul>

<h2>5. Hébergement</h2>
<p>Le site web est hébergé par un prestataire d'hébergement professionnel. Les coordonnées de l'hébergeur sont disponibles sur demande.</p>

<h2>6. Propriété Intellectuelle</h2>
<p>L'ensemble du contenu du site (textes, images, vidéos, logos, etc.) est protégé par le droit d'auteur et appartient à CGA ou à ses partenaires. Toute reproduction, distribution, modification, adaptation, retransmission ou publication de ces différents éléments est strictement interdite sans l'accord écrit de CGA.</p>
            ''',
            'content_en': '''
<h2>1. Company Presentation</h2>
<p><strong>Code, Growth Alive (CGA)</strong> is a Simplified Joint Stock Company (SAS) under Congolese law, incorporated and registered in accordance with the Uniform Act relating to the law of commercial companies and Economic Interest Grouping (AUSCGIE).</p>

<h2>2. Identification</h2>
<ul>
    <li><strong>Company name:</strong> CODE, GROWTH ALIVE "CGA"</li>
    <li><strong>Legal form:</strong> Simplified Joint Stock Company (SAS)</li>
    <li><strong>Headquarters:</strong> 14, Avenue Mulendema, Cahi District, Ibanda Commune, Bukavu, South Kivu, DRC</li>
    <li><strong>Duration:</strong> 99 years from its registration in the Trade and Personal Property Credit Register</li>
    <li><strong>Financial year:</strong> From January 1st to December 31st of each year</li>
</ul>

<h2>3. Corporate Purpose</h2>
<p>The Company's purpose, both in the République Démocratique du Congo and abroad, is:</p>
<ul>
    <li>Development, design, sale and implementation of software solutions and computer applications</li>
    <li>Creation and development of websites, mobile applications and digital platforms</li>
    <li>Provision of artificial intelligence services, data analysis and innovative technology solutions</li>
    <li>Consulting and support in digital transformation of businesses</li>
    <li>Professional training in information and communication technologies</li>
    <li>Installation, maintenance and technical support of computer systems</li>
    <li>Graphic design, multimedia design and production of digital content</li>
    <li>And generally, all commercial, industrial, financial, movable or immovable property operations directly or indirectly related to the corporate purpose</li>
</ul>

<h2>4. Contact</h2>
<ul>
    <li><strong>Email:</strong> contact@cga.cd</li>
    <li><strong>Phone:</strong> +243 905 250 715</li>
    <li><strong>Website:</strong> www.cga.cd</li>
</ul>

<h2>5. Hosting</h2>
<p>The website is hosted by a professional hosting provider. Hosting provider details are available upon request.</p>

<h2>6. Intellectual Property</h2>
<p>All website content (texts, images, videos, logos, etc.) is protected by copyright and belongs to CGA or its partners. Any reproduction, distribution, modification, adaptation, retransmission or publication of these various elements is strictly prohibited without the written consent of CGA.</p>
            ''',
            'is_active': True,
        }
    )
    
    # Politique de confidentialité
    LegalPage.objects.get_or_create(
        slug='politique-confidentialite',
        defaults={
            'title_fr': 'Politique de Confidentialité',
            'title_en': 'Privacy Policy',
            'page_type': 'privacy',
            'content_fr': '''
<h2>1. Introduction</h2>
<p>La protection de vos données personnelles est une priorité pour Code, Growth Alive (CGA). Cette politique de confidentialité décrit comment nous collectons, utilisons, stockons et protégeons vos informations personnelles.</p>

<h2>2. Données Collectées</h2>
<p>Nous pouvons collecter les types de données suivants :</p>
<ul>
    <li><strong>Informations d'identification :</strong> nom, prénom, adresse email, numéro de téléphone</li>
    <li><strong>Informations professionnelles :</strong> entreprise, poste, secteur d'activité</li>
    <li><strong>Données de navigation :</strong> adresse IP, type de navigateur, pages visitées, durée de visite</li>
    <li><strong>Données de communication :</strong> messages envoyés via nos formulaires de contact</li>
</ul>

<h2>3. Utilisation des Données</h2>
<p>Vos données personnelles sont utilisées pour :</p>
<ul>
    <li>Répondre à vos demandes de contact et de devis</li>
    <li>Améliorer nos services et votre expérience utilisateur</li>
    <li>Vous envoyer des informations sur nos produits et services (avec votre consentement)</li>
    <li>Respecter nos obligations légales et réglementaires</li>
</ul>

<h2>4. Protection des Données</h2>
<p>CGA met en œuvre des mesures de sécurité techniques et organisationnelles appropriées pour protéger vos données personnelles contre tout accès, modification, divulgation ou destruction non autorisés.</p>

<h2>5. Partage des Données</h2>
<p>Nous ne vendons ni ne louons vos données personnelles à des tiers. Vos données peuvent être partagées avec :</p>
<ul>
    <li>Nos prestataires de services techniques (hébergement, maintenance)</li>
    <li>Les autorités compétentes, si requis par la loi</li>
</ul>

<h2>6. Vos Droits</h2>
<p>Conformément à la législation en vigueur, vous disposez des droits suivants :</p>
<ul>
    <li>Droit d'accès à vos données personnelles</li>
    <li>Droit de rectification de données inexactes</li>
    <li>Droit à l'effacement de vos données</li>
    <li>Droit de limitation du traitement</li>
    <li>Droit d'opposition au traitement</li>
    <li>Droit à la portabilité des données</li>
</ul>

<h2>7. Cookies</h2>
<p>Notre site utilise des cookies pour améliorer votre expérience de navigation et analyser le trafic. Vous pouvez gérer vos préférences de cookies dans les paramètres de votre navigateur.</p>

<h2>8. Contact</h2>
<p>Pour toute question concernant cette politique de confidentialité ou l'exercice de vos droits, contactez-nous à : <strong>privacy@cga.cd</strong></p>
            ''',
            'content_en': '''
<h2>1. Introduction</h2>
<p>Protecting your personal data is a priority for Code, Growth Alive (CGA). This privacy policy describes how we collect, use, store and protect your personal information.</p>

<h2>2. Data Collected</h2>
<p>We may collect the following types of data:</p>
<ul>
    <li><strong>Identification information:</strong> name, first name, email address, phone number</li>
    <li><strong>Professional information:</strong> company, position, business sector</li>
    <li><strong>Navigation data:</strong> IP address, browser type, pages visited, visit duration</li>
    <li><strong>Communication data:</strong> messages sent via our contact forms</li>
</ul>

<h2>3. Data Usage</h2>
<p>Your personal data is used to:</p>
<ul>
    <li>Respond to your contact and quote requests</li>
    <li>Improve our services and your user experience</li>
    <li>Send you information about our products and services (with your consent)</li>
    <li>Comply with our legal and regulatory obligations</li>
</ul>

<h2>4. Data Protection</h2>
<p>CGA implements appropriate technical and organizational security measures to protect your personal data against unauthorized access, modification, disclosure or destruction.</p>

<h2>5. Data Sharing</h2>
<p>We do not sell or rent your personal data to third parties. Your data may be shared with:</p>
<ul>
    <li>Our technical service providers (hosting, maintenance)</li>
    <li>Competent authorities, if required by law</li>
</ul>

<h2>6. Your Rights</h2>
<p>In accordance with applicable legislation, you have the following rights:</p>
<ul>
    <li>Right of access to your personal data</li>
    <li>Right to rectification of inaccurate data</li>
    <li>Right to erasure of your data</li>
    <li>Right to restriction of processing</li>
    <li>Right to object to processing</li>
    <li>Right to data portability</li>
</ul>

<h2>7. Cookies</h2>
<p>Our site uses cookies to improve your browsing experience and analyze traffic. You can manage your cookie preferences in your browser settings.</p>

<h2>8. Contact</h2>
<p>For any questions regarding this privacy policy or exercising your rights, contact us at: <strong>privacy@cga.cd</strong></p>
            ''',
            'is_active': True,
        }
    )
    
    # Conditions d'utilisation
    LegalPage.objects.get_or_create(
        slug='conditions-utilisation',
        defaults={
            'title_fr': 'Conditions Générales d\'Utilisation',
            'title_en': 'Terms of Use',
            'page_type': 'terms',
            'content_fr': '''
<h2>1. Acceptation des Conditions</h2>
<p>En accédant et en utilisant le site web de Code, Growth Alive (CGA), vous acceptez d'être lié par les présentes conditions générales d'utilisation. Si vous n'acceptez pas ces conditions, veuillez ne pas utiliser notre site.</p>

<h2>2. Utilisation du Site</h2>
<p>Vous vous engagez à utiliser ce site de manière légale et responsable. Il est interdit de :</p>
<ul>
    <li>Utiliser le site à des fins illégales ou non autorisées</li>
    <li>Tenter d'accéder de manière non autorisée à nos systèmes ou réseaux</li>
    <li>Transmettre des virus, malwares ou tout autre code malveillant</li>
    <li>Collecter des informations sur d'autres utilisateurs sans leur consentement</li>
    <li>Interférer avec le bon fonctionnement du site</li>
</ul>

<h2>3. Propriété Intellectuelle</h2>
<p>Tous les contenus présents sur ce site (textes, images, logos, graphiques, logiciels) sont la propriété exclusive de CGA ou de ses partenaires et sont protégés par les lois sur la propriété intellectuelle.</p>

<h2>4. Services Proposés</h2>
<p>CGA s'efforce de fournir des informations précises et à jour sur ses services. Toutefois, nous nous réservons le droit de modifier, suspendre ou interrompre tout ou partie de nos services à tout moment sans préavis.</p>

<h2>5. Limitation de Responsabilité</h2>
<p>CGA ne saurait être tenu responsable de :</p>
<ul>
    <li>Tout dommage direct ou indirect résultant de l'utilisation ou de l'impossibilité d'utiliser le site</li>
    <li>Toute interruption, erreur ou omission dans le contenu du site</li>
    <li>Tout virus ou autre élément nuisible transmis via le site</li>
    <li>Les contenus des sites tiers vers lesquels notre site pourrait rediriger</li>
</ul>

<h2>6. Liens Externes</h2>
<p>Notre site peut contenir des liens vers des sites web externes. CGA n'est pas responsable du contenu de ces sites et ne peut garantir leur disponibilité ou leur conformité.</p>

<h2>7. Modification des Conditions</h2>
<p>CGA se réserve le droit de modifier ces conditions générales d'utilisation à tout moment. Les modifications entrent en vigueur dès leur publication sur le site. Il est de votre responsabilité de consulter régulièrement ces conditions.</p>

<h2>8. Droit Applicable</h2>
<p>Les présentes conditions générales sont régies par le droit congolais. Tout litige relatif à l'utilisation du site sera soumis à la compétence exclusive des tribunaux de Bukavu, République Démocratique du Congo.</p>

<h2>9. Contact</h2>
<p>Pour toute question concernant ces conditions d'utilisation, contactez-nous à : <strong>legal@cga.cd</strong></p>
            ''',
            'content_en': '''
<h2>1. Acceptance of Terms</h2>
<p>By accessing and using the Code, Growth Alive (CGA) website, you agree to be bound by these terms of use. If you do not accept these terms, please do not use our site.</p>

<h2>2. Use of the Site</h2>
<p>You agree to use this site legally and responsibly. It is forbidden to:</p>
<ul>
    <li>Use the site for illegal or unauthorized purposes</li>
    <li>Attempt to gain unauthorized access to our systems or networks</li>
    <li>Transmit viruses, malware or any other malicious code</li>
    <li>Collect information about other users without their consent</li>
    <li>Interfere with the proper functioning of the site</li>
</ul>

<h2>3. Intellectual Property</h2>
<p>All content on this site (texts, images, logos, graphics, software) is the exclusive property of CGA or its partners and is protected by intellectual property laws.</p>

<h2>4. Services Offered</h2>
<p>CGA strives to provide accurate and up-to-date information about its services. However, we reserve the right to modify, suspend or discontinue all or part of our services at any time without notice.</p>

<h2>5. Limitation of Liability</h2>
<p>CGA cannot be held responsible for:</p>
<ul>
    <li>Any direct or indirect damage resulting from the use or inability to use the site</li>
    <li>Any interruption, error or omission in the site content</li>
    <li>Any virus or other harmful element transmitted via the site</li>
    <li>The contents of third-party sites to which our site may redirect</li>
</ul>

<h2>6. External Links</h2>
<p>Our site may contain links to external websites. CGA is not responsible for the content of these sites and cannot guarantee their availability or compliance.</p>

<h2>7. Modification of Terms</h2>
<p>CGA reserves the right to modify these terms of use at any time. Modifications take effect upon publication on the site. It is your responsibility to regularly consult these terms.</p>

<h2>8. Applicable Law</h2>
<p>These general terms are governed by Congolese law. Any dispute relating to the use of the site will be submitted to the exclusive jurisdiction of the courts of Bukavu, République Démocratique du Congo.</p>

<h2>9. Contact</h2>
<p>For any questions regarding these terms of use, contact us at: <strong>legal@cga.cd</strong></p>
            ''',
            'is_active': True,
        }
    )
    
    # Statuts
    LegalPage.objects.get_or_create(
        slug='statuts',
        defaults={
            'title_fr': 'Statuts de la Société',
            'title_en': 'Company Statutes',
            'page_type': 'statuts',
            'company_name': 'CODE, GROWTH ALIVE « CGA »',
            'company_form': 'Société par Actions Simplifiée (SAS)',
            'headquarters_address': '14, Avenue Mulendema, Quartier Cahi, Commune d\'Ibanda, Bukavu, Sud-Kivu, RDC',
            'content_fr': '''
<h2>TITRE I : FORME - DÉNOMINATION - SIÈGE - OBJET - DURÉE</h2>

<h3>Article 1 : Forme</h3>
<p>Il est créé entre les soussignés et tous ceux qui deviendront ultérieurement propriétaires d'actions de la Société, une société par actions simplifiée (SAS) régie par l'Acte uniforme relatif au droit des sociétés commerciales et du groupement d'intérêt économique (AUSCGIE) et par les présents statuts.</p>

<h3>Article 2 : Dénomination</h3>
<p>La Société a pour dénomination : <strong>CODE, GROWTH ALIVE « CGA »</strong></p>

<h3>Article 3 : Siège</h3>
<p>Le siège social est fixé à : <strong>14, Avenue Mulendema, Quartier Cahi, Commune d'Ibanda, Ville de Bukavu, Province du Sud-Kivu, République Démocratique du Congo.</strong></p>
<p>Il peut être transféré en tout autre endroit de la même ville ou dans une autre ville par simple décision du Président de la Société, sous réserve de ratification par la prochaine assemblée générale ordinaire des actionnaires.</p>

<h3>Article 4 : Objet</h3>
<p>La Société a pour objet, tant en République Démocratique du Congo qu'à l'étranger :</p>
<ul>
    <li>Le développement, la conception, la vente et la mise en œuvre de solutions logicielles et applications informatiques destinées aux entreprises, institutions et particuliers</li>
    <li>La création et le développement de sites web, d'applications mobiles et de plateformes numériques</li>
    <li>La fourniture de services d'intelligence artificielle, d'analyse de données (data science), de machine learning et de solutions technologiques innovantes</li>
    <li>Le conseil en systèmes et logiciels informatiques, l'accompagnement en transformation digitale des entreprises</li>
    <li>La formation professionnelle en technologies de l'information et de la communication</li>
    <li>L'installation, la maintenance et le support technique de systèmes informatiques, de réseaux et d'infrastructures IT</li>
    <li>La conception graphique, le design multimédia, la production de contenus numériques et audiovisuels</li>
    <li>Le développement et la commercialisation de produits technologiques innovants</li>
    <li>La prestation de services de cybersécurité et de protection des données</li>
    <li>L'hébergement web, le cloud computing et les services d'infrastructure informatique</li>
    <li>La participation de la Société, par tous moyens, dans toutes entreprises ou sociétés créées ou à créer, ayant un objet similaire ou connexe</li>
    <li>Et généralement, toutes opérations commerciales, industrielles, financières, mobilières ou immobilières se rattachant directement ou indirectement à l'objet social ci-dessus ou susceptibles d'en faciliter la réalisation</li>
</ul>

<h3>Article 5 : Durée</h3>
<p>La durée de la Société est fixée à <strong>quatre-vingt-dix-neuf (99) ans</strong> à compter de la date de son immatriculation au Registre de Commerce et du Crédit Mobilier, sauf dissolution anticipée ou prorogation décidée par l'assemblée générale des actionnaires.</p>

<h2>TITRE II : CAPITAL SOCIAL - ACTIONS</h2>

<h3>Article 6 : Capital Social</h3>
<p>Le capital social est fixé conformément aux dispositions statutaires et peut être augmenté ou réduit selon les modalités prévues par l'AUSCGIE et les présents statuts.</p>

<h3>Article 7 : Actions</h3>
<p>Les actions sont nominatives. Elles donnent droit, dans la propriété de l'actif social, dans le partage des bénéfices et dans le boni de liquidation, à une part proportionnelle à la quotité du capital qu'elles représentent.</p>

<h2>TITRE III : ADMINISTRATION ET DIRECTION</h2>

<h3>Article 8 : Président de la Société</h3>
<p>La Société est dirigée par un Président nommé par décision collective des actionnaires. Le Président représente la Société dans tous les actes de la vie civile et est investi des pouvoirs les plus étendus pour agir au nom de la Société dans toutes les circonstances.</p>

<h2>TITRE IV : ASSEMBLÉES GÉNÉRALES</h2>

<h3>Article 9 : Assemblées</h3>
<p>Les décisions collectives des actionnaires sont prises en assemblée générale ordinaire ou extraordinaire, ou par consultation écrite, dans les conditions prévues par l'AUSCGIE et les présents statuts.</p>

<h2>TITRE V : EXERCICE SOCIAL - COMPTES SOCIAUX</h2>

<h3>Article 10 : Exercice Social</h3>
<p>L'exercice social commence le <strong>1er janvier</strong> et se termine le <strong>31 décembre</strong> de chaque année.</p>
<p>Par exception, le premier exercice commencera à la date d'immatriculation de la Société au Registre de Commerce et du Crédit Mobilier et se terminera le 31 décembre de la même année.</p>

<h3>Article 11 : Comptes Annuels</h3>
<p>À la clôture de chaque exercice, le Président dresse l'inventaire, les comptes annuels et un rapport de gestion conformément aux dispositions légales en vigueur.</p>

<h2>TITRE VI : DISSOLUTION - LIQUIDATION</h2>

<h3>Article 12 : Dissolution</h3>
<p>À l'expiration de la Société ou en cas de dissolution anticipée, l'assemblée générale règle le mode de liquidation et nomme un ou plusieurs liquidateurs dont elle détermine les pouvoirs.</p>

<h2>TITRE VII : CONTESTATIONS</h2>

<h3>Article 13 : Contestations</h3>
<p>Toutes contestations qui peuvent s'élever pendant la durée de la Société ou lors de sa liquidation, soit entre les actionnaires et la Société, soit entre les actionnaires eux-mêmes, concernant les affaires sociales, l'exécution ou l'interprétation des présents statuts, seront soumises à la juridiction des tribunaux compétents de Bukavu, République Démocratique du Congo.</p>
            ''',
            'content_en': '''
<h2>TITLE I: FORM - NAME - HEADQUARTERS - PURPOSE - DURATION</h2>

<h3>Article 1: Form</h3>
<p>A simplified joint-stock company (SAS) is hereby created between the undersigned and all those who subsequently become owners of shares in the Company, governed by the Uniform Act on the law of commercial companies and economic interest grouping (AUSCGIE) and by these statutes.</p>

<h3>Article 2: Name</h3>
<p>The Company's name is: <strong>CODE, GROWTH ALIVE "CGA"</strong></p>

<h3>Article 3: Headquarters</h3>
<p>The registered office is located at: <strong>14, Avenue Mulendema, Cahi District, Ibanda Commune, City of Bukavu, South Kivu Province, République Démocratique du Congo.</strong></p>
<p>It may be transferred to any other location in the same city or to another city by simple decision of the Company's President, subject to ratification by the next ordinary general meeting of shareholders.</p>

<h3>Article 4: Purpose</h3>
<p>The Company's purpose, both in the République Démocratique du Congo and abroad, is:</p>
<ul>
    <li>Development, design, sale and implementation of software solutions and computer applications for businesses, institutions and individuals</li>
    <li>Creation and development of websites, mobile applications and digital platforms</li>
    <li>Provision of artificial intelligence services, data analysis (data science), machine learning and innovative technology solutions</li>
    <li>Consulting in computer systems and software, support in digital transformation of businesses</li>
    <li>Professional training in information and communication technologies</li>
    <li>Installation, maintenance and technical support of computer systems, networks and IT infrastructure</li>
    <li>Graphic design, multimedia design, production of digital and audiovisual content</li>
    <li>Development and marketing of innovative technological products</li>
    <li>Provision of cybersecurity and data protection services</li>
    <li>Web hosting, cloud computing and IT infrastructure services</li>
    <li>Company participation, by any means, in all businesses or companies created or to be created, having a similar or related purpose</li>
    <li>And generally, all commercial, industrial, financial, movable or immovable property operations directly or indirectly related to the above corporate purpose or likely to facilitate its realization</li>
</ul>

<h3>Article 5: Duration</h3>
<p>The Company's duration is set at <strong>ninety-nine (99) years</strong> from the date of its registration in the Trade and Personal Property Credit Register, except for early dissolution or extension decided by the general meeting of shareholders.</p>

<h2>TITLE II: SHARE CAPITAL - SHARES</h2>

<h3>Article 6: Share Capital</h3>
<p>The share capital is set in accordance with statutory provisions and may be increased or reduced according to the procedures provided by AUSCGIE and these statutes.</p>

<h3>Article 7: Shares</h3>
<p>Shares are registered. They confer rights in the ownership of corporate assets, in the distribution of profits and in the liquidation bonus, proportional to the capital quota they represent.</p>

<h2>TITLE III: ADMINISTRATION AND MANAGEMENT</h2>

<h3>Article 8: Company President</h3>
<p>The Company is managed by a President appointed by collective decision of the shareholders. The President represents the Company in all civil acts and has the most extensive powers to act on behalf of the Company in all circumstances.</p>

<h2>TITLE IV: GENERAL MEETINGS</h2>

<h3>Article 9: Meetings</h3>
<p>Collective decisions of shareholders are made at ordinary or extraordinary general meetings, or by written consultation, under the conditions provided by AUSCGIE and these statutes.</p>

<h2>TITLE V: FINANCIAL YEAR - COMPANY ACCOUNTS</h2>

<h3>Article 10: Financial Year</h3>
<p>The financial year begins on <strong>January 1st</strong> and ends on <strong>December 31st</strong> of each year.</p>
<p>Exceptionally, the first financial year will begin on the date of registration of the Company in the Trade and Personal Property Credit Register and will end on December 31st of the same year.</p>

<h3>Article 11: Annual Accounts</h3>
<p>At the end of each financial year, the President prepares the inventory, annual accounts and a management report in accordance with applicable legal provisions.</p>

<h2>TITLE VI: DISSOLUTION - LIQUIDATION</h2>

<h3>Article 12: Dissolution</h3>
<p>Upon expiry of the Company or in case of early dissolution, the general meeting regulates the liquidation method and appoints one or more liquidators whose powers it determines.</p>

<h2>TITLE VII: DISPUTES</h2>

<h3>Article 13: Disputes</h3>
<p>All disputes that may arise during the life of the Company or during its liquidation, either between shareholders and the Company, or between shareholders themselves, concerning corporate affairs, execution or interpretation of these statutes, shall be submitted to the jurisdiction of the competent courts of Bukavu, République Démocratique du Congo.</p>
            ''',
            'is_active': True,
        }
    )


def reverse_func(apps, schema_editor):
    LegalPage = apps.get_model('website', 'LegalPage')
    LegalPage.objects.filter(
        slug__in=['mentions-legales', 'politique-confidentialite', 'conditions-utilisation', 'statuts']
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0005_legalpage'),
    ]

    operations = [
        migrations.RunPython(create_legal_pages, reverse_func),
    ]
