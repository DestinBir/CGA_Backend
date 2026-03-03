"use client";
import CheckIcon from "@/assets/check.svg";
import { twMerge } from "tailwind-merge";
import { motion } from "framer-motion";

const pricingTiers = [
  {
    title: "Gratuit",
    monthlyPrice: 0,
    buttonText: "Essayez gratuitement",
    popular: false,
    inverse: false,
    features: [
      "Entrez en contact avec nous",
      "Faite connaissance de services",
      "Une assistance professionnelle",
      "Feedback par rapport aux services",
      "Une assistance basique",
    ],
  },
  {
    title: "Pro",
    monthlyPrice: 9,
    buttonText: "Commandez",
    popular: true,
    inverse: true,
    features: [
      "Entrez en contact avec nous",
      "Faite connaissance de services",
      "Une assistance professionnelle",
      "Feedback par rapport aux services",
      "Une assistance complète",
      "Un design et son impression",
      "Un truc en plus que le basique n'a pas",
    ],
  },
  {
    title: "Business",
    monthlyPrice: 19,
    buttonText: "Commandez",
    popular: false,
    inverse: false,
    features: [
      "Entrez en contact avec nous",
      "Faite connaissance de services",
      "Une assistance professionnelle",
      "Feedback par rapport aux services",
      "Une assistance complète",
      "Un design et son impression",
      "Un truc en plus que le basique n'a pas",
      "Un deuxième truc en plus que le basique n'a pas",
      "Un troisième truc en plus que le basique n'a pas",
      "Du pro business quoi",
    ],
  },
];

export const Pricing = () => {
  return (
    <section className="py-24 bg-white">
      <div className="container">
        <div className="section-heading">
          <h2 className="section-title">Notre gamme de prix</h2>
          <p className="section-description mt-5">
            Accès gratuit à nos services. Passez à de versions supérieures pour
            des tâches illimitées, une meilleure expérience et des
            fonctionnalités exclusives.
          </p>
        </div>
        <div className="flex flex-col gap-6 items-center mt-10 lg:flex-row lg:items-end lg:justify-center">
          {pricingTiers.map(
            ({
              title,
              monthlyPrice,
              buttonText,
              popular,
              inverse,
              features,
            }) => (
              <div
                key={title}
                className={twMerge(
                  "card",
                  inverse === true && "border-black bg-black text-white"
                )}
              >
                <div className="flex justify-between">
                  <h3
                    className={twMerge(
                      "text-lg font-bold text-black/50",
                      inverse === true && "text-white/60"
                    )}
                  >
                    {title}
                  </h3>
                  {popular === true && (
                    <div className="inline-flex text-sm px-4 py-1.5 rounded-xl border border-white/20">
                      <motion.span
                        animate={{
                          backgroundPositionX: "100%",
                        }}
                        transition={{
                          duration: 1,
                          repeat: Infinity,
                          ease: "linear",
                          repeatType: "loop",
                        }}
                        className="bg-[linear-gradient(to_right,#DD7DDF,#E1CD86,#BBCB92,#71C2EF,#3BFFFF,#DD7DDF,#E1CD86,#BBCB92,#71C2EF,#3BFFFF,#DD7DDF)] [background-size:200%] text-transparent bg-clip-text font-medium"
                      >
                        Populaire
                      </motion.span>
                    </div>
                  )}
                </div>
                <div className="flex items-baseline gap-1 mt-[30px]">
                  <span className="text-4xl font-bold tracking-tighter leading-none">
                    ${monthlyPrice}
                  </span>

                  <span className="tracking-tight font-bold text-black/50">
                    /service
                  </span>
                </div>
                <button
                  className={twMerge(
                    "btn btn-primary w-full mt-[30px]",
                    inverse === true && "bg-white text-black"
                  )}
                >
                  {buttonText}
                </button>
                <ul className="flex flex-col gap-5 mt-8">
                  {features.map((feature) => (
                    <li
                      key={feature}
                      className="text-sm flex items-center gap-4"
                    >
                      <CheckIcon className="h-6 w-6" />
                      <span>{feature}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )
          )}
        </div>
      </div>
    </section>
  );
};
