import Image from "next/image";
import logo from "@/assets/LogoCGA.png";
import SocialX from "@/assets/social-x.svg";
import SocialInsta from "@/assets/social-insta.svg";
import SocialLinkedIn from "@/assets/social-linkedin.svg";
import SocialYoutube from "@/assets/social-youtube.svg";

export const Footer = () => {
  return (
    <footer className="bg-black text-[#BCBCBC] text-sm py-10 text-center">
      <div className="container">
        <div className="inline-flex relative before:content-[''] before:top-2 before:bottom-0 before:w-full before:blur before:absolute">
          <Image src={logo} height={100} alt="CGA logo" className="relative" />
        </div>
        <nav className="flex flex-col md:flex-row md:justify-center gap-6 mt-6">
          <a className="hover:text-white" href="#">Services</a>
          <a className="hover:text-white" href="#">Portfolio</a>
          <a className="hover:text-white" href="#">Projets</a>
          <a className="hover:text-white" href="#">Clients</a>
          <a className="hover:text-white" href="#">Blog</a>
          <a className="hover:text-white" href="#">Contact</a>
        </nav>
        <div className="flex justify-center gap-6 mt-6">
          <SocialX />
          <SocialInsta />
          <SocialLinkedIn />
          <SocialYoutube />
        </div>
        <p className="mt-6">
          &copy; 2025 Code Growth Alive. All rights reserved.
        </p>
      </div>
    </footer>
  );
};
