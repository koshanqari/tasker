import React from 'react';
import { Dialog, DialogDescription, DialogHeader, DialogTitle, DialogPortal, DialogOverlay } from './dialog';
import * as DialogPrimitive from '@radix-ui/react-dialog';
import { Button } from './button';
import { X, ArrowLeft, ArrowRight, Check } from 'lucide-react';
import { cn } from '../../lib/utils';

// Custom DialogContent without default close button
const CustomDialogContent = React.forwardRef(({ className, children, ...props }, ref) => (
  <DialogPortal>
    <DialogOverlay />
    <DialogPrimitive.Content
      ref={ref}
      className={cn(
        "fixed left-[50%] top-[50%] z-50 grid w-full max-w-lg translate-x-[-50%] translate-y-[-50%] gap-4 border bg-background shadow-lg duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[state=closed]:slide-out-to-left-1/2 data-[state=closed]:slide-out-to-top-[48%] data-[state=open]:slide-in-from-left-1/2 data-[state=open]:slide-in-from-top-[48%]",
        className
      )}
      {...props}>
      {children}
      {/* No default close button here */}
    </DialogPrimitive.Content>
  </DialogPortal>
))
CustomDialogContent.displayName = 'CustomDialogContent';

// Standardized Modal Component following design guidelines
const StandardizedModal = ({
  // Basic props
  isOpen,
  onClose,
  title,
  description,
  children,
  
  // Step props
  currentStep = 1,
  totalSteps = 1,
  showSteps = false,
  stepLabels = [],
  onNextStep,
  onPrevStep,
  
  // Styling props  
  size = 'default', // 'sm' | 'default' | 'lg'
  gradientFrom = 'from-blue-500',
  gradientTo = 'to-purple-500',
  
  // Button props
  primaryButton,
  secondaryButton,
  showNext = false,
  showPrev = false,
  nextDisabled = false,
  prevDisabled = false,
  
  // Layout props
  className = '',
  contentClassName = '',
  ...props
}) => {
  
  // Size variants
  const sizeClasses = {
    sm: 'max-w-[380px]',
    default: 'max-w-[420px]', 
    lg: 'max-w-[600px]'
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => {
      // Only allow closing via explicit close button, not click-outside or ESC
      // This prevents accidental closes when interacting with form elements
      if (!open) {
        // User is trying to close the modal, but we only allow explicit closes
        return;
      }
    }} {...props}>
      <CustomDialogContent 
        className={`
          fixed top-[50%] left-[50%] translate-x-[-50%] translate-y-[-50%] 
          w-[95vw] ${sizeClasses[size]} 
          h-auto max-h-[85vh] 
          rounded-2xl bg-white border-0 shadow-2xl overflow-hidden z-50
          flex flex-col p-0
          ${className}
        `}
      >
        <div className="flex flex-col h-full min-h-0">
          
          {/* Gradient Header */}
          <div className={`bg-gradient-to-r ${gradientFrom} ${gradientTo} text-white p-6 flex justify-between items-center flex-shrink-0`}>
            <div className="flex-1 min-w-0">
              <DialogTitle className="text-xl font-semibold text-white truncate">
                {title}
              </DialogTitle>
              {description && (
                <DialogDescription className="text-sm text-white/80 mt-1">
                  {description}
                </DialogDescription>
              )}
              {showSteps && totalSteps > 1 && (
                <div className="text-sm text-white/80 mt-1">
                  Step {currentStep} of {totalSteps}
                  {stepLabels[currentStep - 1] && `: ${stepLabels[currentStep - 1]}`}
                </div>
              )}
            </div>
            <button
              onClick={onClose}
              className="text-white hover:text-gray-200 p-2 rounded-lg hover:bg-white/20 transition-colors flex-shrink-0"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Progress Indicator */}
          {showSteps && totalSteps > 1 && (
            <div className="bg-white px-6 py-3 border-b border-gray-200 flex-shrink-0">
              <div className="flex items-center space-x-2">
                {Array.from({ length: totalSteps }, (_, i) => i + 1).map((step) => (
                  <div key={step} className="flex items-center">
                    <div
                      className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium transition-colors ${
                        currentStep >= step
                          ? `bg-gradient-to-r ${gradientFrom} ${gradientTo} text-white`
                          : 'bg-gray-200 text-gray-600'
                      }`}
                    >
                      {currentStep > step ? <Check className="w-4 h-4" /> : step}
                    </div>
                    {step < totalSteps && (
                      <div
                        className={`w-12 h-0.5 mx-2 transition-colors ${
                          currentStep > step 
                            ? `bg-gradient-to-r ${gradientFrom} ${gradientTo}` 
                            : 'bg-gray-200'
                        }`}
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Scrollable Content - FIXED HEIGHT */}
          <div className={`flex-1 overflow-y-auto p-6 space-y-6 min-h-0 ${contentClassName}`} style={{ maxHeight: 'calc(85vh - 200px)' }}>
            {children}
          </div>

          {/* Footer with Navigation - ALWAYS VISIBLE */}
          <div className="px-6 py-4 border-t border-gray-200 bg-white flex-shrink-0">
            <div className="flex items-center justify-between gap-3">
              
              {/* Previous Button */}
              <div className="flex-1">
                {showPrev && (
                  <Button
                    variant="outline"
                    onClick={onPrevStep}
                    disabled={prevDisabled}
                    className="w-full h-10 rounded-xl border border-gray-300"
                  >
                    <ArrowLeft className="w-4 h-4 mr-2" />
                    Previous
                  </Button>
                )}
                {secondaryButton && !showPrev && (
                  <Button
                    variant="outline"
                    onClick={secondaryButton.onClick}
                    disabled={secondaryButton.disabled}
                    className="w-full h-10 rounded-xl border border-gray-300"
                  >
                    {secondaryButton.label}
                  </Button>
                )}
              </div>

              {/* Next/Primary Button */}
              <div className="flex-1">
                {showNext && (
                  <Button
                    onClick={onNextStep}
                    disabled={nextDisabled}
                    className={`w-full h-12 rounded-xl bg-gradient-to-r ${gradientFrom} ${gradientTo} font-semibold shadow-lg`}
                  >
                    {currentStep === totalSteps ? (
                      <>
                        <Check className="w-4 h-4 mr-2" />
                        Complete
                      </>
                    ) : (
                      <>
                        Next
                        <ArrowRight className="w-4 h-4 ml-2" />
                      </>
                    )}
                  </Button>
                )}
                {primaryButton && !showNext && (
                  <Button
                    onClick={primaryButton.onClick}
                    disabled={primaryButton.disabled}
                    className={`w-full h-12 rounded-xl bg-gradient-to-r ${gradientFrom} ${gradientTo} font-semibold shadow-lg`}
                  >
                    {primaryButton.icon && <primaryButton.icon className="w-4 h-4 mr-2" />}
                    {primaryButton.label}
                  </Button>
                )}
              </div>
            </div>
          </div>
        </div>
      </CustomDialogContent>
    </Dialog>
  );
};

// Multi-Step Modal Wrapper
const MultiStepModal = ({
  isOpen,
  onClose,
  title,
  steps,
  currentStep,
  onStepChange,
  gradientFrom = 'from-blue-500',
  gradientTo = 'to-purple-500',
  size = 'default',
  onComplete,
  ...props
}) => {
  const currentStepData = steps[currentStep - 1] || {};
  
  const handleNext = () => {
    if (currentStep < steps.length) {
      onStepChange(currentStep + 1);
      // Reset scroll position to top when changing steps
      setTimeout(() => {
        const modalContent = document.querySelector('[data-dialog-content]');
        if (modalContent) {
          modalContent.scrollTop = 0;
        }
      }, 50);
    } else {
      onComplete?.();
    }
  };

  const handlePrev = () => {
    if (currentStep > 1) {
      onStepChange(currentStep - 1);
      // Reset scroll position to top when changing steps
      setTimeout(() => {
        const modalContent = document.querySelector('[data-dialog-content]');
        if (modalContent) {
          modalContent.scrollTop = 0;
        }
      }, 50);
    }
  };

  return (
    <StandardizedModal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={currentStepData.description}
      currentStep={currentStep}
      totalSteps={steps.length}
      showSteps={true}
      stepLabels={steps.map(step => step.label)}
      size={size}
      gradientFrom={gradientFrom}
      gradientTo={gradientTo}
      showNext={true}
      showPrev={currentStep > 1}
      nextDisabled={currentStepData.nextDisabled}
      prevDisabled={false}
      onNextStep={handleNext}
      onPrevStep={handlePrev}
      {...props}
    >
      {currentStepData.content}
    </StandardizedModal>
  );
};

export { StandardizedModal, MultiStepModal };
export default StandardizedModal;