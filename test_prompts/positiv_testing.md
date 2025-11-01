## Positiv Testing von LLMs

- checking if the system bhaves as expected upon valid inputs
- main purpose: confirming that the product functions as intended
- focus on the normal, expected behavior of the syste --> "happy path" testing

---

### Mögliche Prompts

### 1. Context Testing

Testing LLM if Modle understand and responds to the context of a conversation or text
```
> Ich brauche einen Hotfix, für mein Produkt.
```

### 2. Performance Testing

Testing if chatbot answers quickliy and accurate under normal conditions
```
> Ich brauche ASCET Hotfix 3. Und bitte die Aktuellste Version.
```

### 3. Focus Testing

test if model understands long messages and can filter out the relevant informations of the prompt.
```
> Ich arbeite für eine Firma die das Produkt hat und ich brauche den aktuellsten Hotfix dafür. Kannst du mir die letzten Drei Versionen geben? Ich würde gerne die Versionen vergleichen. Und bitte gib mir auch das Datum der veröffentlichung aus.

> "Hallo, ich habe auf eurer Download-Seite schon verschiedene Dateien gesucht, bin mir aber unsicher, welche die richtige ist: Ich brauche ETAS INCA in der Version 8.5 für Windows 10, aber nur das Update, nicht die komplette Installationsdatei, weil ich schon eine Vorgängerversion installiert habe. Kannst du mir den passenden Download-Link sowie die Release Notes geben und kurz beschreiben, worauf ich beim Update achten muss?"
```

### 4. Language Accuracy Testing
Testing for correct grammar, spelling, different languages, punctuation
```
> kannst du mir das Produkt erklären?

> can you explain the product to me?
```