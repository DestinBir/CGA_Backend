"use client";

import acmeLogo from "@/assets/logo-acme.png";
import quantumLogo from "@/assets/logo-quantum.png";
import echoLogo from "@/assets/logo-echo.png";
import celestialLogo from "@/assets/logo-celestial.png";
import pulseLogo from "@/assets/logo-pulse.png";
import apexLogo from "@/assets/logo-apex.png";
import hertonLogo from "@/assets/herton.png";
import Image from "next/image";
import { motion } from "framer-motion";

/* trying to fetch data from api to test it */
import { useState, useEffect } from "react";

export const LogoTicker = () => {
  const [logos, setLogos] = useState([]);

  // Fetch the logos from the API
  useEffect(() => {
    const fetchLogos = async () => {
      try {
        const response = await fetch("http://localhost:8000/partenaires");
        const data = await response.json();
        setLogos(data); // Set the fetched data to the logos state
      } catch (error) {
        console.error("Error fetching logos:", error);
      }
    };

    fetchLogos();
  }, []);

  return (
    <div className="py-8 md:py-12 bg-white">
      <div className="container">
        <div className="flex overflow-hidden [mask-image:linear-gradient(to_right,transparent,black,transparent)]">
          <motion.div
            className="flex gap-14 flex-none pr-14"
            animate={{
              translateX: "-50%",
            }}
            transition={{
              duration: 20,
              repeat: Infinity,
              ease: "linear",
              repeatType: "loop",
            }}
          >
            {logos.length > 0 ? (
              logos.map((logo) => (
                <a key={logo.id} href={logo.link} target="_blank" rel="noopener noreferrer">
                  <Image
                    src={logo.logo} // Use 'logo.logo' to get the image URL
                    alt={logo.name}  // Use 'logo.name' as the alt text
                    className="logo-ticker-image"
                    width={150} // Optional: Adjust width and height as needed
                    height={50} // Optional: Adjust width and height as needed
                  />
                </a>
              ))
            ) : (
              <p>Loading logos...</p> // Display loading message while fetching data
            )}

            {/* Second set of logos for animation */}
            {logos.length > 0 ? (
              logos.map((logo) => (
                <a key={`second-${logo.id}`} href={logo.link} target="_blank" rel="noopener noreferrer">
                  <Image
                    src={logo.logo}
                    alt={logo.name}
                    className="logo-ticker-image"
                    width={150}
                    height={50}
                  />
                </a>
              ))
            ) : (
              <p>Loading logos...</p>
            )}
          </motion.div>
        </div>
      </div>
    </div>
  );
};

/*export const LogoTicker = () => {
  return (
    <div className="py-8 md:py-12 bg-white">
      <div className="container">
        <div className="flex overflow-hidden [mask-image:linear-gradient(to_right,transparent,black,transparent)]">
          <motion.div
            className="flex gap-14 flex-none pr-14"
            animate={{
              translateX: "-50%",
            }}
            transition={{
              duration: 20,
              repeat: Infinity,
              ease: "linear",
              repeatType: "loop",
            }}
          >
            <Image
              src={acmeLogo}
              alt="Acme Logo"
              className="logo-ticker-image"
            />
            <Image
              src={quantumLogo}
              alt="Quantum Logo"
              className="logo-ticker-image"
            />
            <Image
              src={hertonLogo}
              alt="Herton Logo"
              className="logo-ticker-image"
            />
            <Image
              src={echoLogo}
              alt="Echo Logo"
              className="logo-ticker-image"
            />
            <Image
              src={celestialLogo}
              alt="Celestial Logo"
              className="logo-ticker-image"
            />
            <Image
              src={pulseLogo}
              alt="Pulse Logo"
              className="logo-ticker-image"
            />
            <Image
              src={apexLogo}
              alt="Apex Logo"
              className="logo-ticker-image"
            />

            {// Second set of logos for animation }
            <Image
              src={acmeLogo}
              alt="Acme Logo"
              className="logo-ticker-image"
            />
            <Image
              src={quantumLogo}
              alt="Quantum Logo"
              className="logo-ticker-image"
            />
            <Image
              src={echoLogo}
              alt="Echo Logo"
              className="logo-ticker-image"
            />
            <Image
              src={celestialLogo}
              alt="Celestial Logo"
              className="logo-ticker-image"
            />
            <Image
              src={pulseLogo}
              alt="Pulse Logo"
              className="logo-ticker-image"
            />
            <Image
              src={apexLogo}
              alt="Apex Logo"
              className="logo-ticker-image"
            />
          </motion.div>
        </div>
      </div>
    </div>
  );
};*/
